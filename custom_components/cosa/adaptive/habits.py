"""Only explicitly attributed, read-back-confirmed preferences qualify."""
from collections import defaultdict
from datetime import datetime
from statistics import median
from zoneinfo import ZoneInfo


def suggestions(events, timezone_name, now):
    groups = defaultdict(list)
    zone = ZoneInfo(timezone_name)
    for event in events[-1000:]:
        if event.get('source') != 'user_ha' or event.get('confirmed') is not True:
            continue
        stamp = event.get('timestamp', 0)
        if not 0 <= now - stamp <= 28 * 86400 or event.get('profile') not in ('home', 'sleep', 'away', 'custom'):
            continue
        date = datetime.fromtimestamp(stamp, zone)
        minute = date.hour * 60 + date.minute
        groups[(date.weekday(), event['profile'], minute // 30)].append((date.date(), minute))
    result = []
    for (day, profile, _), rows in groups.items():
        if len({date for date, _ in rows}) < 3:
            continue
        minute = int(median(value for _, value in rows))
        result.append({'day': day, 'time': f'{minute // 60:02}:{minute % 60:02}',
                       'profile': profile, 'count': len(rows), 'accepted': False})
    return result[:14]
