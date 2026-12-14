"""Exact legacy payload contracts; all HTTP sessions are synthetic."""
import asyncio

import aiohttp
import pytest

from custom_components.cosa.api import CosaAPI, CosaAPIError


class Response:
    def __init__(self, data):
        self.data = data

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def json(self):
        return self.data


class Session:
    def __init__(self, data=None, error=None):
        self.data = {'ok': 1} if data is None else data
        self.calls = []
        self.error = error

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if self.error:
            raise self.error
        return Response(self.data)


async def test_mode_and_profile_payloads():
    session = Session()
    api = CosaAPI(session)
    rollback = {'mode': 'schedule', 'option': 'sleep'}
    assert await api.set_mode('fixture', 'turbo', duration=20, rollback=rollback, token='fake-test-token')
    assert session.calls[-1][1]['json'] == {'endpoint': 'fixture', 'mode': 'turbo', 'duration': 20, 'rollback': rollback}
    assert session.calls[-1][1]['headers']['authtoken'] == 'fake-test-token'
    assert await api.set_target_temperatures('fixture', 24, 18, 20, 22)
    assert session.calls[-1][1]['json'] == {'endpoint': 'fixture', 'targetTemperatures': {'home': 24, 'away': 18, 'sleep': 20, 'custom': 22}}
    assert await api.set_device_settings('fixture', calibration=0, open_window_enable=False, open_window_duration=15)
    assert session.calls[-1][1]['json'] == {'endpoint': 'fixture', 'calibration': 0, 'openWindowEnable': False, 'openWindowDuration': 15}


async def test_combi_payload_legacy_filtering_is_documented():
    session = Session()
    api = CosaAPI(session)
    assert await api.set_combi_settings('fixture', {'pidWindowLow': 0, 'pidWindowHigh': 0, 'cooling': False, 'childLock': True})
    assert session.calls[-1][1]['json'] == {'endpoint': 'fixture', 'combiSettings': {'pidWindowLow': 0, 'pidWindowHigh': 0, 'heating': True}}


async def test_read_shapes_and_rejected_ack():
    session = Session({'ok': 1, 'endpoint': {'temperature': 22}})
    assert await CosaAPI(session).get_endpoint_detail('fixture') == {'temperature': 22}
    session.data = {'ok': 1, 'hourly': [], 'daily': []}
    assert await CosaAPI(session).get_forecast('place') == session.data
    session.data = {'ok': 1, 'report': {'summary': {'runtimes': {'total': 100}}}}
    assert await CosaAPI(session).get_reports('fixture') == session.data['report']
    session.data = {'ok': 0, 'code': 'synthetic'}
    with pytest.raises(CosaAPIError):
        await CosaAPI(session).get_endpoint_detail('fixture')
    assert not await CosaAPI(session).set_mode('fixture', 'manual')


@pytest.mark.parametrize('error', [asyncio.TimeoutError(), aiohttp.ClientConnectionError('fixture')])
async def test_no_write_retry_on_unknown_outcome(error):
    session = Session(error=error)
    assert not await CosaAPI(session).set_target_temperatures('fixture', 24, 18, 20, 22)
    assert len(session.calls) == 1


async def test_no_payload_or_response_in_logs(caplog):
    session = Session({'ok': 1, 'password': 'synthetic-secret', 'email': 'fixture@example.invalid'})
    with caplog.at_level('DEBUG'):
        await CosaAPI(session).set_mode('private-endpoint', 'manual')
        await CosaAPI(session).set_target_temperatures('private-endpoint', 24, 18, 20, 22)
    assert 'synthetic-secret' not in caplog.text
    assert 'private-endpoint' not in caplog.text
