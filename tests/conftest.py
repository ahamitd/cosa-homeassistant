"""Shared fixtures."""

from __future__ import annotations

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.cosa.const import CONF_ENDPOINT_ID, DOMAIN

ENTRY_DATA = {
    "email": "user@example.com",
    "password": "secret",
    CONF_ENDPOINT_ID: "ep1",
}

ENDPOINT = {"id": "ep1", "name": "Ev", "place": "place1", "mode": "auto", "option": "home"}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
def config_entry(hass) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="Ev", data=dict(ENTRY_DATA))
    entry.add_to_hass(hass)
    return entry
