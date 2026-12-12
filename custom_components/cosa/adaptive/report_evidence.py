"""Bounded, allowlisted report evidence for inspecting an unknown Cosa schema.

This does not interpret report rows as training data, infer request parameters,
or make network requests. Unknown values, including unknown numeric values, are
redacted rather than copied from the raw API response.
"""
from __future__ import annotations

import json
import re

from .forecast import number, timestamp

MAX_ROWS = 9
MAX_COMPLETE_ROWS = 256
MAX_FIELDS = 24
MAX_BYTES = 24_000
MAX_SCAN = 100_000
REDACTED = '[redacted]'

TIME_KEYS = frozenset(('time', 'timestamp', 'date', 'datetime', 'createdat', 'updatedat', 'ts'))
TEMPERATURE_KEYS = frozenset((
    'temperature', 'roomtemperature', 'indoortemperature', 'outdoortemperature',
    'placetemperature', 'outsidetemperature', 'targettemperature', 'settemperature', 'homeTemperature'.lower(),
    'awaytemperature', 'sleeptemperature', 'customtemperature', 'indoor', 'outdoor', 'target',
))
STATE_KEYS = frozenset(('combistateon', 'pairlost', 'combistate', 'heating', 'heatingstate', 'heatrequest', 'heatingrequest',
                        'mode', 'option', 'profile', 'openwindowstate', 'isconnected', 'powerstate'))
STATE_VALUES = frozenset(('on', 'off', 'open', 'closed', 'manual', 'auto', 'schedule',
                          'turbo', 'ventilation', 'home', 'sleep', 'away', 'custom',
                          'frozen', 'heating', 'cooling', 'unknown'))


def normalized(key):
    return re.sub(r'[_\-]', '', key).lower() if isinstance(key, str) else ''


def safe_key(key):
    # Preserve schema field names; omit IDs, email addresses, timestamps and paths used as keys.
    if isinstance(key, str) and re.fullmatch(r'[A-Za-z][A-Za-z_]{0,47}', key):
        return key
    return '[redacted_key]'


def kind(value):
    if value is None:
        return 'null'
    if isinstance(value, bool):
        return 'boolean'
    if isinstance(value, (float, int)):
        return 'number'
    if isinstance(value, str):
        return 'string'
    if isinstance(value, dict):
        return 'object'
    if isinstance(value, list):
        return 'array'
    return 'unsupported'


def scalar(key, value):
    name = normalized(key)
    if value is None:
        return None
    if name in TIME_KEYS:
        stamp = timestamp(value)
        return stamp if stamp is not None else REDACTED
    if name in TEMPERATURE_KEYS:
        result = number(value, -60, 60)
        return result if result is not None else REDACTED
    if name in STATE_KEYS:
        if type(value) is bool:
            return value
        if isinstance(value, str) and value in STATE_VALUES:
            return value
    return REDACTED


def positions(length, maximum=MAX_ROWS):
    if not length:
        return []
    return sorted({round(i * (length - 1) / max(1, min(maximum, length) - 1))
                   for i in range(min(maximum, length))})


def inspect_value(value, depth=0, key=''):
    result = {'type': kind(value)}
    if isinstance(value, dict):
        result['field_count'] = len(value)
        if depth < 4:
            result['fields'] = [
                {'key': safe_key(field), **inspect_value(child, depth + 1, field)}
                for field, child in list(value.items())[:MAX_FIELDS]
            ]
        result['truncated'] = len(value) > MAX_FIELDS or depth >= 4
    elif isinstance(value, list):
        result['length'] = len(value)
        if depth < 4:
            result['examples'] = [
                {'index': index, **inspect_value(value[index], depth + 1, key)}
                for index in positions(len(value), 3)
            ]
        result['truncated'] = len(value) > 3 or depth >= 4
    else:
        result['value'] = scalar(key, value)
    return result


def row_example(row):
    if isinstance(row, dict):
        return [{'key': safe_key(key), 'type': kind(value),
                 'value': scalar(key, value) if not isinstance(value, (dict, list)) else REDACTED}
                for key, value in list(row.items())[:MAX_FIELDS]]
    if isinstance(row, list):
        # Positional numbers have no verified units/semantics; never export as guessed temperatures.
        return [{'index': index, 'type': kind(value), 'value': REDACTED}
                for index, value in enumerate(row[:MAX_FIELDS])]
    return {'type': kind(row), 'value': REDACTED}


def report_evidence(report):
    result = {
        'source': '/api/endpoints/getReportsAnalyzed',
        'request_parameter_names': ['endpoint'],
        'requested_period': 'unknown_default',
        'range_parameters_verified': False,
        'training_imported': False,
        'reason': 'report_schema_unverified',
    }
    if not isinstance(report, dict):
        result['reason'] = 'report_missing_or_invalid'
        return result
    result['report_field_names'] = [safe_key(key) for key in list(report)[:MAX_FIELDS]]
    rows = report.get('data')
    result['data_structure'] = inspect_value(rows)
    if isinstance(rows, list):
        result['row_count'] = len(rows)
        result['sampled_rows'] = [{'index': index, 'fields': row_example(rows[index])}
                                  for index in positions(len(rows))]
        fields = {}
        inventory = {}
        required = {'temperature': 0, 'outdoor': 0, 'heat': 0}
        for row in rows[:MAX_SCAN]:
            if not isinstance(row, dict):
                continue
            for field, value in list(row.items())[:MAX_FIELDS]:
                label = safe_key(field)
                if label not in inventory and len(inventory) >= 64:
                    continue
                item = inventory.setdefault(label, {'present': 0, 'null': 0, 'types': set()})
                item['present'] += 1
                item['null'] += value is None
                item['types'].add(kind(value))
            required['temperature'] += number(row.get('temperature'), 0, 50) is not None
            required['outdoor'] += any(number(row.get(key), -60, 60) is not None
                                       for key in ('outdoorTemperature', 'placeTemperature', 'outsideTemperature'))
            required['heat'] += type(row.get('combiStateOn')) is bool
        result['field_inventory'] = {key: {**item, 'types': sorted(item['types'])}
                                     for key, item in list(inventory.items())[:64]}
        result['named_measurement_counts'] = required
        result['assessment'] = {
            'outdoor_measurements_seen': required['outdoor'] > 0,
            'heating_events_seen': required['heat'] > 0,
            'indoor_measurements_seen': required['temperature'] > 0,
            'sparse_event_continuity_verified': False,
            'historical_regime_verified': False,
            'can_train_rc_model': False,
        }
        # A small complete report is more useful than repeatedly sampling away state changes.
        result['cleaned_rows'] = []
        if len(rows) <= MAX_COMPLETE_ROWS:
            for row in rows:
                if not isinstance(row, dict):
                    continue
                result['cleaned_rows'].append({
                    safe_key(key): scalar(key, value)
                    for key, value in list(row.items())[:MAX_FIELDS]
                    if normalized(key) in TIME_KEYS | TEMPERATURE_KEYS | STATE_KEYS
                    and not isinstance(value, (dict, list))
                })
        result['complete_rows_exported'] = len(rows) == len(result['cleaned_rows'])
        # No timestamp column is selected automatically. Each named candidate is measured separately.
        for row in rows[:MAX_SCAN]:
            if not isinstance(row, dict):
                continue
            for field, value in list(row.items())[:MAX_FIELDS]:
                if normalized(field) not in TIME_KEYS:
                    continue
                stamp = timestamp(value)
                if stamp is not None:
                    fields.setdefault(safe_key(field), []).append(stamp)
        result['timestamp_candidates'] = {}
        for field, stamps in fields.items():
            ordered = sorted(set(stamps))
            deltas = [right - left for left, right in zip(ordered, ordered[1:])]
            result['timestamp_candidates'][field] = {
                'valid_rows': len(stamps), 'distinct': len(ordered),
                'minimum_utc_epoch': ordered[0], 'maximum_utc_epoch': ordered[-1],
                'span_days': (ordered[-1] - ordered[0]) / 86400,
                'minimum_interval_seconds': min(deltas) if deltas else None,
                'maximum_interval_seconds': max(deltas) if deltas else None,
            }
        result['scan_truncated'] = len(rows) > MAX_SCAN
    elif isinstance(rows, dict):
        result['reason'] = 'columnar_or_keyed_report_unverified'
    else:
        result['reason'] = 'report_data_missing_or_invalid'
    # Bound the payload even for pathological nested dictionaries or long API strings.
    if len(json.dumps(result, allow_nan=False).encode()) > MAX_BYTES:
        result.pop('data_structure', None)
        result.pop('sampled_rows', None)
        result['evidence_truncated'] = True
        if len(json.dumps(result, allow_nan=False).encode()) > MAX_BYTES:
            result.pop('cleaned_rows', None)
            result['complete_rows_exported'] = False
    return result
