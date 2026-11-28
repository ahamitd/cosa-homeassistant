"""Setup, retry and polling cadence tests."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, patch

import pytest

from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState

from custom_components.cosa.api import CosaAPIError, CosaAuthError
from custom_components.cosa.const import DOMAIN

from .conftest import ENDPOINT

API = "custom_components.cosa.api.CosaAPI"


@pytest.fixture
def mock_api():
    with (
        patch(f"{API}.login", AsyncMock(return_value="t1")) as login,
        patch(f"{API}.get_endpoint_detail", AsyncMock(return_value=dict(ENDPOINT))) as detail,
        patch(f"{API}.get_forecast", AsyncMock(return_value={"currently": {"temperature": 5}})) as forecast,
        patch(f"{API}.get_reports", AsyncMock(return_value={"stats": {}})) as reports,
    ):
        yield {"login": login, "detail": detail, "forecast": forecast, "reports": reports}


async def test_setup_success(hass, config_entry, mock_api):
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    coordinator = hass.data[DOMAIN][config_entry.entry_id]["coordinator"]
    assert coordinator.data["endpoint"]["id"] == "ep1"
    assert coordinator.data["forecast"] == {"currently": {"temperature": 5}}


async def test_setup_retries_when_network_down(hass, config_entry, mock_api):
    mock_api["login"].side_effect = CosaAPIError("offline")

    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_setup_retries_when_first_refresh_fails(hass, config_entry, mock_api):
    mock_api["detail"].side_effect = CosaAPIError("500")

    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_setup_starts_reauth_on_bad_credentials(hass, config_entry, mock_api):
    mock_api["login"].side_effect = CosaAuthError("bad password")

    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert any(f["context"]["source"] == SOURCE_REAUTH for f in flows)


async def test_auth_failure_during_polling_starts_reauth(hass, config_entry, mock_api):
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    coordinator = hass.data[DOMAIN][config_entry.entry_id]["coordinator"]

    mock_api["detail"].side_effect = CosaAuthError("password changed")
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert any(f["context"]["source"] == SOURCE_REAUTH for f in flows)


async def test_forecast_and_reports_polled_less_often(hass, config_entry, mock_api, freezer):
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    coordinator = hass.data[DOMAIN][config_entry.entry_id]["coordinator"]

    for _ in range(3):
        freezer.tick(timedelta(seconds=15))
        await coordinator.async_refresh()

    assert mock_api["detail"].await_count == 4
    assert mock_api["forecast"].await_count == 1
    assert mock_api["reports"].await_count == 1
    assert coordinator.data["forecast"] == {"currently": {"temperature": 5}}

    freezer.tick(timedelta(minutes=30))
    await coordinator.async_refresh()
    assert mock_api["forecast"].await_count == 2
    assert mock_api["reports"].await_count == 1

    freezer.tick(timedelta(minutes=30))
    await coordinator.async_refresh()
    assert mock_api["forecast"].await_count == 3
    assert mock_api["reports"].await_count == 2


async def test_failed_forecast_keeps_cached_value_and_retries(hass, config_entry, mock_api, freezer):
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    coordinator = hass.data[DOMAIN][config_entry.entry_id]["coordinator"]

    freezer.tick(timedelta(minutes=31))
    mock_api["forecast"].return_value = {}
    await coordinator.async_refresh()
    assert coordinator.data["forecast"] == {"currently": {"temperature": 5}}

    freezer.tick(timedelta(seconds=15))
    await coordinator.async_refresh()
    assert mock_api["forecast"].await_count == 3


async def test_unload(hass, config_entry, mock_api):
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED


async def test_setup_backfills_unique_id(hass, config_entry, mock_api):
    assert config_entry.unique_id is None

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.unique_id == "ep1"


async def test_outdoor_humidity_reported_as_percent(hass, config_entry, mock_api):
    mock_api["forecast"].return_value = {"hourly": [{"humidity": 0.96}]}

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    humidity = [
        s for s in hass.states.async_all("sensor")
        if s.attributes.get("device_class") == "humidity" and s.state == "96.0"
    ]
    assert humidity
