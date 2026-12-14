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


class ReturnObserver:
    """Correlate contiguous raw timer readbacks. Never confer control capability."""

    def __init__(self):
        self.pending = None
        self.status = 'not_observed'
        self.previous = None

    def gap(self):
        if self.pending:
            self.status = 'interrupted'
        self.pending = self.previous = None

    def observe(self, sample, endpoint):
        from .forecast import timestamp
        now = sample.timestamp
        if sample.connected is not True:
            self.gap()
            return
        previous = self.previous
        if previous and not 0 < now - previous.timestamp <= 45:
            self.gap()
            previous = None
        self.previous = sample
        mode = sample.mode
        if self.pending:
            expected, timer, due = self.pending
            if mode == timer:
                if timestamp(endpoint.get('rollbackAt')) != due or now > due + 45:
                    self.status = 'timer_changed_or_overdue'
                    self.pending = None
                return
            self.pending = None
            if not due <= now <= due + 45:
                self.status = 'outside_expiry_window'
            elif (sample.usable and sample.regime == expected.regime and
                  (sample.mode, sample.profile, sample.target) ==
                  (expected.mode, expected.profile, expected.target)):
                self.status = 'matching_readback_at_expiry'
            else:
                self.status = 'different_readback'
        elif mode in ('ventilation', 'turbo') and previous and previous.usable:
            due = timestamp(endpoint.get('rollbackAt'))
            rollback = endpoint.get('rollback')
            if (due and now < due <= now + 180 * 60 and previous.target is not None
                    and isinstance(rollback, dict) and rollback.get('mode') == previous.mode
                    and rollback.get('option') == previous.profile):
                self.pending = previous, mode, due
                self.status = 'observing'
            else:
                self.status = 'unverified_timer_metadata'
