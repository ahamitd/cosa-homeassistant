"""CosaAPI token handling tests, using a fake aiohttp session."""

from __future__ import annotations

import asyncio
from collections import defaultdict, deque

import aiohttp
import pytest

from custom_components.cosa.api import CosaAPI, CosaAPIError, CosaAuthError
from custom_components.cosa.const import (
    ENDPOINT_GET_ENDPOINT,
    ENDPOINT_GET_FORECAST,
    ENDPOINT_LOGIN,
    ENDPOINT_SET_TARGET_TEMPERATURES,
)


class FakeResponse:
    def __init__(self, status: int, payload):
        self.status = status
        self._payload = payload

    async def json(self, content_type=None):
        return self._payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class FakeSession:
    def __init__(self):
        self.responses: dict[str, deque] = defaultdict(deque)
        self.calls: list[tuple[str, dict, dict]] = []

    def queue(self, path: str, *items) -> None:
        self.responses[path].extend(items)

    def post(self, url, json=None, headers=None, timeout=None):
        path = url.split("kiwi-api.nuvia.com.tr", 1)[1]
        self.calls.append((path, json, dict(headers or {})))
        item = self.responses[path].popleft()
        if isinstance(item, BaseException):
            raise item
        status, payload = item
        return FakeResponse(status, payload)

    def calls_to(self, path: str) -> list[tuple[str, dict, dict]]:
        return [c for c in self.calls if c[0] == path]


def ok_login(token: str):
    return (200, {"ok": 1, "authToken": token})


@pytest.fixture
def session() -> FakeSession:
    return FakeSession()


@pytest.fixture
def api(session) -> CosaAPI:
    return CosaAPI(session, "user@example.com", "secret")


async def test_login_stores_token(api, session):
    session.queue(ENDPOINT_LOGIN, ok_login("t1"))

    assert await api.login() == "t1"
    assert api.token == "t1"
    assert session.calls[0][1] == {"email": "user@example.com", "password": "secret"}


async def test_login_rejected_raises_auth_error(api, session):
    session.queue(ENDPOINT_LOGIN, (200, {"ok": 0, "code": 111}))

    with pytest.raises(CosaAuthError):
        await api.login()
    assert api.token is None


async def test_login_without_credentials_raises_auth_error(session):
    with pytest.raises(CosaAuthError):
        await CosaAPI(session).login()
    assert session.calls == []


async def test_first_request_logs_in_lazily(api, session):
    session.queue(ENDPOINT_LOGIN, ok_login("t1"))
    session.queue(ENDPOINT_GET_ENDPOINT, (200, {"ok": 1, "endpoint": {"id": "ep1"}}))

    assert await api.get_endpoint_detail("ep1") == {"id": "ep1"}
    assert session.calls_to(ENDPOINT_GET_ENDPOINT)[0][2]["authtoken"] == "t1"


async def test_expired_token_relogins_and_retries(api, session):
    session.queue(ENDPOINT_LOGIN, ok_login("old"), ok_login("new"))
    session.queue(
        ENDPOINT_GET_ENDPOINT,
        (200, {"ok": 0, "code": 104}),
        (200, {"ok": 1, "endpoint": {"id": "ep1"}}),
    )
    await api.login()

    assert await api.get_endpoint_detail("ep1") == {"id": "ep1"}
    calls = session.calls_to(ENDPOINT_GET_ENDPOINT)
    assert [c[2]["authtoken"] for c in calls] == ["old", "new"]
    assert api.token == "new"


async def test_http_401_relogins_and_retries(api, session):
    session.queue(ENDPOINT_LOGIN, ok_login("old"), ok_login("new"))
    session.queue(
        ENDPOINT_GET_ENDPOINT,
        (401, None),
        (200, {"ok": 1, "endpoint": {"id": "ep1"}}),
    )
    await api.login()

    assert await api.get_endpoint_detail("ep1") == {"id": "ep1"}


async def test_relogin_rejected_raises_auth_error(api, session):
    session.queue(ENDPOINT_LOGIN, ok_login("old"), (200, {"ok": 0, "code": 111}))
    session.queue(ENDPOINT_GET_ENDPOINT, (200, {"ok": 0, "code": 104}))
    await api.login()

    with pytest.raises(CosaAuthError):
        await api.get_endpoint_detail("ep1")


async def test_still_401_after_relogin_raises_auth_error(api, session):
    session.queue(ENDPOINT_LOGIN, ok_login("old"), ok_login("new"))
    session.queue(ENDPOINT_GET_ENDPOINT, (401, None), (401, None))
    await api.login()

    with pytest.raises(CosaAuthError):
        await api.get_endpoint_detail("ep1")


async def test_login_server_error_is_not_auth_error(api, session):
    session.queue(ENDPOINT_LOGIN, (200, {"ok": 0, "code": 100}))

    with pytest.raises(CosaAPIError) as exc_info:
        await api.login()
    assert not isinstance(exc_info.value, CosaAuthError)


async def test_missing_token_code_relogins(api, session):
    session.queue(ENDPOINT_LOGIN, ok_login("old"), ok_login("new"))
    session.queue(
        ENDPOINT_GET_ENDPOINT,
        (200, {"ok": 0, "code": 102}),
        (200, {"ok": 1, "endpoint": {"id": "ep1"}}),
    )
    await api.login()

    assert await api.get_endpoint_detail("ep1") == {"id": "ep1"}


async def test_token_error_after_relogin_raises_auth_error(api, session):
    session.queue(ENDPOINT_LOGIN, ok_login("old"), ok_login("new"))
    session.queue(
        ENDPOINT_GET_ENDPOINT,
        (200, {"ok": 0, "code": 104}),
        (200, {"ok": 0, "code": 104}),
    )
    await api.login()

    with pytest.raises(CosaAuthError):
        await api.get_endpoint_detail("ep1")


async def test_non_token_error_does_not_relogin(api, session):
    # Unknown device with a valid token returns body code 401 over HTTP 200.
    session.queue(ENDPOINT_LOGIN, ok_login("t1"))
    session.queue(
        ENDPOINT_GET_ENDPOINT, (200, {"ok": 0, "code": 401, "error": {"code": 401}})
    )
    await api.login()

    with pytest.raises(CosaAPIError) as exc_info:
        await api.get_endpoint_detail("ep1")
    assert not isinstance(exc_info.value, CosaAuthError)
    assert len(session.calls_to(ENDPOINT_LOGIN)) == 1


async def test_sends_integration_user_agent(api, session):
    session.queue(ENDPOINT_LOGIN, ok_login("t1"))

    await api.login()

    assert session.calls[0][2]["User-Agent"].startswith("HomeAssistant-Cosa")


@pytest.mark.parametrize(
    "error", [aiohttp.ClientConnectionError("boom"), asyncio.TimeoutError()]
)
async def test_network_errors_raise_api_error(api, session, error):
    session.queue(ENDPOINT_LOGIN, error)

    with pytest.raises(CosaAPIError) as exc_info:
        await api.login()
    assert not isinstance(exc_info.value, CosaAuthError)


async def test_forecast_swallows_errors(api, session):
    session.queue(ENDPOINT_LOGIN, ok_login("t1"))
    session.queue(ENDPOINT_GET_FORECAST, aiohttp.ClientConnectionError("boom"))

    assert await api.get_forecast("place1") == {}


async def test_command_returns_false_on_network_error(api, session):
    session.queue(ENDPOINT_LOGIN, ok_login("t1"))
    session.queue(ENDPOINT_SET_TARGET_TEMPERATURES, asyncio.TimeoutError())

    assert await api.set_target_temperatures("ep1", 21, 18, 19, 22) is False


async def test_command_relogins_with_fresh_token(api, session):
    session.queue(ENDPOINT_LOGIN, ok_login("old"), ok_login("new"))
    session.queue(
        ENDPOINT_SET_TARGET_TEMPERATURES,
        (200, {"ok": 0, "code": 104}),
        (200, {"ok": 1}),
    )
    await api.login()

    assert await api.set_target_temperatures("ep1", 21, 18, 19, 22) is True
    calls = session.calls_to(ENDPOINT_SET_TARGET_TEMPERATURES)
    assert calls[-1][2]["authtoken"] == "new"
