"""User-approved local profile plan, distinct from the Cosa native program."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo


def parse_plan(text):
    """One transition per line: weekday(0=Monday) HH:MM profile."""
    if not isinstance(text, str) or len(text) > 12000:
        raise ValueError('invalid_plan')
    plan, seen = [], set()
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 3:
            raise ValueError('invalid_plan')
        day, clock, profile = parts
        try:
            hour, minute = map(int, clock.split(':'))
            day = int(day)
        except (ValueError, TypeError):
            raise ValueError('invalid_plan') from None
        if not 0 <= day <= 6 or not 0 <= hour <= 23 or not 0 <= minute <= 59 or profile not in ('home', 'sleep', 'away', 'custom'):
            raise ValueError('invalid_plan')
        key = (day, hour, minute)
        if key in seen:
            raise ValueError('invalid_plan')
        seen.add(key)
        plan.append((day, hour, minute, profile))
        if len(plan) > 84:
            raise ValueError('invalid_plan')
    return sorted(plan)


def next_transition(plan, now, timezone_name):
    zone = ZoneInfo(timezone_name)
    local = datetime.fromtimestamp(now, zone)
    candidates = []
    for offset in range(8):
        date = local.date() + timedelta(days=offset)
        for day, hour, minute, profile in plan:
            if date.weekday() != day:
                continue
            candidate = datetime(date.year, date.month, date.day, hour, minute, tzinfo=zone, fold=0)
            utc = candidate.astimezone(timezone.utc)
            # Nonexistent spring-forward wall times are skipped. Fall-back runs once.
            if utc.astimezone(zone).replace(tzinfo=None) != candidate.replace(tzinfo=None):
                continue
            if utc.timestamp() > now:
                candidates.append((utc.timestamp(), profile))
    return min(candidates) if candidates else None
