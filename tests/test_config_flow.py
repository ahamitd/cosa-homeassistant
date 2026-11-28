"""Config and reauth flow tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType

from custom_components.cosa.api import CosaAPIError, CosaAuthError
from custom_components.cosa.const import CONF_ENDPOINT_ID, DOMAIN

API = "custom_components.cosa.api.CosaAPI"
USER_INPUT = {"email": "user@example.com", "password": "secret"}


@pytest.fixture(autouse=True)
def no_setup():
    with patch("custom_components.cosa.async_setup_entry", AsyncMock(return_value=True)):
        yield


async def test_user_flow_single_device(hass):
    with (
        patch(f"{API}.login", AsyncMock(return_value="t1")),
        patch(f"{API}.get_endpoints", AsyncMock(return_value=[{"id": "ep1", "name": "Ev"}])),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}, data=USER_INPUT
        )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Ev"
    assert result["data"] == {**USER_INPUT, CONF_ENDPOINT_ID: "ep1"}


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (CosaAuthError("bad"), "invalid_auth"),
        (CosaAPIError("offline"), "cannot_connect"),
        (RuntimeError("boom"), "unknown"),
    ],
)
async def test_user_flow_login_errors(hass, error, expected):
    with patch(f"{API}.login", AsyncMock(side_effect=error)):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}, data=USER_INPUT
        )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": expected}


async def test_user_flow_no_devices(hass):
    with (
        patch(f"{API}.login", AsyncMock(return_value="t1")),
        patch(f"{API}.get_endpoints", AsyncMock(return_value=[])),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}, data=USER_INPUT
        )

    assert result["errors"] == {"base": "no_devices"}


async def test_reauth_updates_password(hass, config_entry):
    result = await config_entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"

    with patch(f"{API}.login", AsyncMock(return_value="t2")):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"email": "user@example.com", "password": "new-secret"}
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert config_entry.data["password"] == "new-secret"
    assert config_entry.data[CONF_ENDPOINT_ID] == "ep1"


async def test_reauth_invalid_password_shows_error(hass, config_entry):
    result = await config_entry.start_reauth_flow(hass)

    with patch(f"{API}.login", AsyncMock(side_effect=CosaAuthError("bad"))):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"email": "user@example.com", "password": "wrong"}
        )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}
    assert config_entry.data["password"] == "secret"


async def test_user_flow_sets_unique_id(hass):
    with (
        patch(f"{API}.login", AsyncMock(return_value="t1")),
        patch(f"{API}.get_endpoints", AsyncMock(return_value=[{"id": "ep1", "name": "Ev"}])),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}, data=USER_INPUT
        )

    assert result["result"].unique_id == "ep1"


async def test_user_flow_aborts_duplicate_device(hass):
    MockConfigEntry(domain=DOMAIN, unique_id="ep1", data={}).add_to_hass(hass)

    with (
        patch(f"{API}.login", AsyncMock(return_value="t1")),
        patch(f"{API}.get_endpoints", AsyncMock(return_value=[{"id": "ep1", "name": "Ev"}])),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}, data=USER_INPUT
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_select_endpoint_aborts_duplicate_device(hass):
    MockConfigEntry(domain=DOMAIN, unique_id="ep2", data={}).add_to_hass(hass)
    endpoints = [{"id": "ep1", "name": "Ev"}, {"id": "ep2", "name": "Ofis"}]

    with (
        patch(f"{API}.login", AsyncMock(return_value="t1")),
        patch(f"{API}.get_endpoints", AsyncMock(return_value=endpoints)),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}, data=USER_INPUT
        )
    assert result["step_id"] == "select_endpoint"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ENDPOINT_ID: "ep2"}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
