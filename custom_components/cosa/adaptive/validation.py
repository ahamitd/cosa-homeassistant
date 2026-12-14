"""Bounded prospective evidence, distinct from reconstructed historical holdout.

Only completed observations survive restart. Pending predictions never cross an
unobserved restart gap. All valid outcomes are reported; readiness uses only the
subset whose observed request continued throughout the forecast scenario.
"""
from math import ceil, isfinite
from statistics import mean

MAX_RECORDS = 400
MIN_MATCHES = 20
COMPARISON_SIZE = 40
LIMITS = {30: .2, 60: .3}
MAX_AGE = 7 * 86400
BASES = {'conditional_model', 'conditional_rate_model', 'rate_model_15m_unvalidated',
         'persistence_model_not_better'}
FIELDS = {'issued', 'observed', 'horizon', 'error', 'baseline_error',
          'scenario_matched', 'family', 'coefficients', 'basis'}


def family(sample, model, source):
    return list(sample.regime) + [source, model.kind]


def valid_number(value, low, high):
    return type(value) in (int, float) and isfinite(value) and low <= value <= high


def decode_records(raw, now):
    if not isinstance(raw, list) or len(raw) > MAX_RECORDS:
        raise ValueError('validation_size_invalid')
    result = []
    for row in raw:
        if not isinstance(row, dict) or set(row) not in (FIELDS, FIELDS | {'candidate_error'}):
            raise ValueError('validation_record_invalid')
        if 'candidate_error' in row and not valid_number(row['candidate_error'], -100, 100):
            raise ValueError('validation_record_invalid')
        identity, coefficients = row['family'], row['coefficients']
        if (row['horizon'] not in (30, 60) or type(row['horizon']) is not int
                or not valid_number(row['issued'], 1, now)
                or not valid_number(row['observed'], 1, now)
                or not 0 <= row['observed'] - row['issued'] - row['horizon'] * 60 <= 45
                or not valid_number(row['error'], -100, 100)
                or not valid_number(row['baseline_error'], 0, 100)
                or type(row['scenario_matched']) is not bool
                or not isinstance(identity, list) or len(identity) != 8
                or any(not (v is None or type(v) in (bool, int, float, str))
                       or (isinstance(v, str) and len(v) > 100)
                       or (type(v) in (int, float) and not isfinite(v)) for v in identity)
                or identity[-2] not in ('live', 'cosa_report_provisional')
                or identity[-1] not in ('rc', 'rate_baseline')
                or not isinstance(coefficients, list) or len(coefficients) != 4
                or any(not valid_number(v, low, high) for v, (low, high) in zip(
                    coefficients, ((0, 1), (0, 15), (-3, 3), (0, 1))))
                or row['basis'] not in BASES):
            raise ValueError('validation_record_invalid')
        if row['observed'] >= now - MAX_AGE:
            result.append(dict(row))
    return result


def summarize(records, identity, now):
    summaries, outcomes = {}, {30: [], 60: []}
    for horizon in (30, 60):
        rows = [r for r in records if r['family'] == identity and r['horizon'] == horizon
                and now - MAX_AGE <= r['observed'] <= now]
        matched = [r for r in rows if r['scenario_matched']
                   and r['basis'] in ('conditional_model', 'conditional_rate_model')]
        outcomes[horizon] = [(abs(r['error']), r['baseline_error']) for r in matched]
        candidates = [r for r in rows if r['scenario_matched'] and 'candidate_error' in r]
        # Older records contain the raw forecast only when it was actually published.
        # Do not treat an old persistence forecast as model evidence.
        pairs = [(abs(r.get('candidate_error', r['error'])), r['baseline_error'])
                 for r in sorted(rows, key=lambda r: r['issued'])
                 if r['scenario_matched'] and ('candidate_error' in r or
                    r['basis'] in ('conditional_model', 'conditional_rate_model'))][-COMPARISON_SIZE:]
        recent_mae = mean(e for e, _ in pairs) if pairs else None
        recent_baseline = mean(b for _, b in pairs) if pairs else None
        comparison = 'collecting'
        if len(pairs) >= MIN_MATCHES:
            comparison = 'model' if recent_mae < recent_baseline else 'persistence'
        errors = sorted(abs(r['error']) for r in rows)
        summaries[horizon] = {
            'samples': len(rows),
            'comparison_samples': len(pairs), 'comparison_mae': recent_mae,
            'comparison_persistence_mae': recent_baseline, 'comparison': comparison,
            'candidate_samples': len(candidates),
            'candidate_mae': mean(abs(r['candidate_error']) for r in candidates) if candidates else None,
            'candidate_persistence_mae': mean(r['baseline_error'] for r in candidates) if candidates else None,
            'fallback_samples': sum(r['basis'] == 'persistence_model_not_better' for r in rows), 'scenario_matched_samples': len(matched),
            'scenario_changed_samples': sum(not r['scenario_matched'] for r in rows),
            'mae': mean(errors) if rows else None,
            'bias': mean(r['error'] for r in rows) if rows else None,
            'p90_absolute_error': errors[ceil(.9 * len(errors)) - 1] if rows else None,
            'persistence_mae': mean(r['baseline_error'] for r in rows) if rows else None,
            'conditional_mae': mean(e for e, _ in outcomes[horizon]) if matched else None,
            'conditional_persistence_mae': mean(e for _, e in outcomes[horizon]) if matched else None,
            'last_observed': max(r['observed'] for r in rows) if rows else None,
            'reason': 'prospective_observations' if rows else 'waiting_for_future_observations',
            'scope': 'published_forecasts_current_model_family',
            'bias_convention': 'prediction_minus_observation',
        }
    return summaries, outcomes
