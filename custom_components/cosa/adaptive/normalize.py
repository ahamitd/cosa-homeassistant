"""Use raw coordinator readings, never optimistic entity state."""
from .forecast import number
from .types import Sample


def setting(endpoint, key):
    nested = endpoint.get('combiSettings')
    nested = nested if isinstance(nested, dict) else {}
    top, child = number(endpoint.get(key)), number(nested.get(key))
    return (top if top is not None else child, top is not None and child is not None and top != child)


def normalize(data, now, forecast):
    endpoint = data.get('endpoint', {})
    endpoint = endpoint if isinstance(endpoint, dict) else {}
    device = endpoint.get('device') or {}
    device = device if isinstance(device, dict) else {}
    profile = endpoint.get('option')
    target = number(endpoint.get(str(profile) + 'Temperature'), 5, 32)
    explicit = number(endpoint.get('targetTemperature'), 5, 32)
    flags = ['receipt_timestamp', 'forecast_outdoor_proxy']
    if target is not None and explicit is not None and abs(target - explicit) > .11:
        flags.append('target_conflict')
    low, conflict_low = setting(endpoint, 'pidWindowLow')
    high, conflict_high = setting(endpoint, 'pidWindowHigh')
    if conflict_low or conflict_high:
        flags.append('settings_conflict')
    settings = endpoint.get('combiSettings') or {}
    if isinstance(settings, dict) and (settings.get('cooling') is True or settings.get('heating') is False):
        flags.append('cooling')
    connected = device.get('isConnected')
    connected = connected if type(connected) is bool else None
    # These strings are candidate schemas only; binary/other states stay unknown.
    window = endpoint.get('openWindowState')
    # Suppress learning on a possible opening. False alone cannot prove closure.
    if window is True:
        window = 'open'
    window = window if window in ('open', 'closed') else 'unknown'
    state = endpoint.get('combiState')
    heat = {'on': True, 'off': False}.get(state) if isinstance(state, str) else None
    return Sample(now, number(endpoint.get('temperature'), 0, 50),
                  forecast.interpolate(now) if forecast.fresh(now) else None,
                  target if target is not None else explicit, heat, connected,
                  endpoint.get('mode'), profile, window,
                  (number(endpoint.get('calibration'), -5, 5),
                   str(device['version'])[:64] if isinstance(device.get('version'), (str, int, float)) else None, low, high,
                   settings.get('heating') if isinstance(settings, dict) else None), tuple(flags))
