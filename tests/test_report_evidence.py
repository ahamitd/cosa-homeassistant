"""Synthetic schema evidence tests do not certify a real Cosa report contract."""
import json

import pytest

from custom_components.cosa.adaptive.report_evidence import report_evidence, MAX_BYTES

NOW = 1797033600


def test_row_evidence_and_observed_range_are_not_period_parameters():
    rows = [{'timestamp': NOW+i*300, 'temperature': 22., 'outdoorTemperature': 0.,
             'targetTemperature': 23., 'combiState': 'on', 'mode': 'schedule'} for i in range(120)]
    evidence = report_evidence({'data': rows, 'summary': {'runtimes': {'total': 999999}}})
    assert evidence['row_count'] == 120
    assert len(evidence['sampled_rows']) == 9
    timing = evidence['timestamp_candidates']['timestamp']
    assert timing['minimum_interval_seconds'] == 300
    assert timing['minimum_utc_epoch'] == NOW
    assert timing['maximum_utc_epoch'] == NOW+119*300
    assert evidence['request_parameter_names'] == ['endpoint']
    assert not evidence['range_parameters_verified'] and not evidence['training_imported']
    assert '999999' not in json.dumps(evidence)


def test_secrets_identifiers_location_and_unknown_values_are_redacted():
    raw = {'data': [{'timestamp': NOW, 'email': 'private@example.invalid', 'token': 'SECRET',
                     'password': 'PRIVATE', 'endpoint': 'private-endpoint', 'latitude': 41.01,
                     'longitude': 29.01, 'customerNumber': 872164,
                     'temperature': 22, 'mode': 'private-mode', 'deviceName': 'Private home',
                     'private@example.invalid': 'anything'}], 'place': 'private-address'}
    encoded = json.dumps(report_evidence(raw))
    for value in ('private@example.invalid', 'SECRET', 'PRIVATE', 'private-endpoint', '41.01',
                  '29.01', '872164', 'private-mode', 'Private home', 'private-address', 'anything'):
        assert value not in encoded
    assert '22.0' in encoded


def test_positional_or_columnar_values_are_not_guessed():
    evidence = report_evidence({'data': [[NOW, 22, -3, 1, 'private']]})
    assert not evidence['timestamp_candidates']
    assert all(item['value'] == '[redacted]' for item in evidence['sampled_rows'][0]['fields'])
    keyed = report_evidence({'data': {'temperature': [22, 23], 'token': ['secret']}})
    assert keyed['reason'] == 'columnar_or_keyed_report_unverified'
    assert 'secret' not in json.dumps(keyed)


@pytest.mark.parametrize('report', [None, [], {'summary': {'averageTemperature': 22}}, {'data': 'private'}])
def test_invalid_and_summary_only_reports_do_not_import(report):
    evidence = report_evidence(report)
    assert not evidence['training_imported']
    assert 'private' not in json.dumps(evidence)


def test_bounded_export_and_nonfinite_values():
    row = {f'field_{index}': 'private'*10000 for index in range(200)}
    row.update(temperature=float('nan'), timestamp=float('inf'))
    evidence = report_evidence({'data': [row]*100001})
    assert len(json.dumps(evidence, allow_nan=False).encode()) <= MAX_BYTES
    assert evidence['scan_truncated']
