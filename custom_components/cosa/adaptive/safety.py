"""No physical capability has been verified. Shadow release is structurally read-only."""
from dataclasses import dataclass

CAPABILITIES = ('forecast_hourly', 'schedule_read', 'temporary_target', 'timer_rollback',
                'window_state', 'heating_only', 'hysteresis_write')


@dataclass(frozen=True)
class Capability:
    state: str = 'unknown'
    source: str = 'no_physical_fixture'


def capabilities():
    return {key: {'state': 'unknown', 'source': 'no_physical_fixture'} for key in CAPABILITIES}


def control_blockers(sample=None):
    blockers = ['active_control_unavailable', 'temporary_target_unverified', 'timer_rollback_unverified']
    if sample is None or not sample.usable:
        blockers.append('data_unavailable')
    if sample is None or sample.window != 'closed':
        blockers.append('window_state_unknown_or_open')
    return blockers
