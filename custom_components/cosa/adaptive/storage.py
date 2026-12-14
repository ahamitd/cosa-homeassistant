"""Versioned bounded HA Store; only allowlisted local numerical records."""
from __future__ import annotations

from dataclasses import asdict
from hashlib import sha256
from math import isfinite
import json

from homeassistant.helpers.storage import Store

from .types import Window
from .validation import decode_records, MAX_RECORDS

MAX_WINDOWS = 25920
MAX_BYTES = 8_000_000


def namespace(entry):
    identity = '\0'.join(str(v) for v in (entry.entry_id, entry.data.get('endpoint_id'), entry.data.get('email')))
    return 'cosa.adaptive.' + sha256(identity.encode()).hexdigest()[:32]


def decode(raw, now, retention):
    if raw is None:
        return [], [], []
    if not isinstance(raw, dict) or raw.get('schema') != 1:
        raise ValueError('storage_schema_invalid')
    source = raw.get('windows')
    if not isinstance(source, list) or len(source) > MAX_WINDOWS:
        raise ValueError('storage_size_invalid')
    windows = []
    last = 0
    for item in source:
        if not isinstance(item, dict) or set(item) != {'timestamp', 'indoor', 'outdoor', 'heat', 'coverage', 'regime'}:
            raise ValueError('storage_record_invalid')
        values = [item[k] for k in ('timestamp', 'indoor', 'outdoor', 'heat', 'coverage')]
        if any(type(value) not in (int, float) or not isfinite(value) for value in values):
            raise ValueError('storage_number_invalid')
        stamp, indoor, outdoor, heat, coverage = values
        regime = item['regime']
        if (not last < stamp <= now or not 0 <= indoor <= 50 or not -60 <= outdoor <= 60
                or not 0 <= heat <= 1 or not .8 <= coverage <= 1
                or not isinstance(regime, list) or len(regime) not in (5, 6)):
            raise ValueError('storage_record_invalid')
        last = stamp
        if stamp >= now - retention * 86400:
            windows.append(Window(stamp, indoor, outdoor, heat, coverage, tuple(regime)))
    events = raw.get('events', [])
    predictions = raw.get('predictions', [])
    if not isinstance(events, list) or not isinstance(predictions, list) or len(events) > 1000 or len(predictions) > 512:
        raise ValueError('storage_journal_invalid')
    clean_events = []
    for event in events:
        if (not isinstance(event, dict) or set(event) - {'timestamp', 'profile', 'source', 'confirmed'}
                or number_timestamp(event.get('timestamp'), now) is None
                or event.get('profile') not in ('home', 'sleep', 'away', 'custom', 'frozen', None)
                or event.get('source') not in ('user_ha', 'external_unknown')
                or type(event.get('confirmed')) is not bool):
            raise ValueError('storage_event_invalid')
        if event['timestamp'] >= now - retention * 86400:
            clean_events.append(event)
    # Prospective readiness is independently rebuilt after restart.
    return windows, clean_events, []


def number_timestamp(value, now):
    return value if type(value) in (float, int) and isfinite(value) and 0 < value <= now else None


class AdaptiveStorage:
    def __init__(self, hass, entry):
        self.hass = hass
        self.store = Store(hass, 1, namespace(entry))
        self.reason = None
        self._pending = False
        self.history_reset_after = 0.0
        self.comfort_data = None
        self.validation_records = []
        self.validation_reason = None

    async def load(self, now, retention):
        self.validation_reason = None
        try:
            raw = await self.store.async_load()
            cutoff = raw.get('history_reset_after', 0.0) if isinstance(raw, dict) else 0.0
            if type(cutoff) not in (int, float) or not isfinite(cutoff) or not 0 <= cutoff <= now:
                raise ValueError('history_cutoff_invalid')
            self.history_reset_after = cutoff
            try:
                self.validation_records = decode_records(raw.get('validation', []) if isinstance(raw, dict) else [], now)
            except (ValueError, TypeError):
                self.validation_records = []
                self.validation_reason = 'validation_invalid'
            decoded = await self.hass.async_add_executor_job(decode, raw, now, retention)
            self.comfort_data = raw.get('comfort') if isinstance(raw, dict) else None
            return decoded
        except Exception:
            self.reason = 'storage_invalid'
            self.validation_records = []
            return [], [], []

    def payload(self, windows, events, predictions, validation=None, comfort=None):
        payload = {'schema': 1, 'history_reset_after': getattr(self, 'history_reset_after', 0.0), 'windows': [asdict(row) for row in windows[-MAX_WINDOWS:]],
                   'events': events[-1000:], 'predictions': predictions[-512:]}
        payload['comfort'] = comfort
        payload['validation'] = list(validation or [])[-MAX_RECORDS:]
        while len(json.dumps(payload, allow_nan=False).encode()) > MAX_BYTES and payload['windows']:
            payload['windows'] = payload['windows'][288:]
        return payload

    def schedule(self, callback):
        if self._pending:
            return
        self._pending = True

        def data():
            self._pending = False
            return callback()

        self.store.async_delay_save(data, 300)

    async def save(self, payload):
        self._pending = False
        await self.store.async_save(payload)
