"""Lightweight live estimate; never alters recorded Attendo totals."""
from datetime import datetime
import math
import time
from zoneinfo import ZoneInfo
from logged_time import DEFAULT_STATE, read_state, locked_seconds

ZONE = ZoneInfo('Africa/Casablanca')
MAX_AGE = 75

def seconds(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0

def stamp(value):
    try:
        t = datetime.fromisoformat(value)
        return t.timestamp() if t.tzinfo is not None else None
    except (TypeError, ValueError, OverflowError):
        return None

def live_timer(snapshot, now=None, read=read_state):
    now = time.time() if now is None else now
    data = (snapshot or {}).get('dashboard') or {}
    report = data.get('report') or {}
    if (snapshot or {}).get('sessions', {}).get('active') is not True or not report:
        return {'type': 'timer', 'state': 'waiting'}
    login, day = report.get('username'), report.get('date')
    base = stamp(report.get('accounted_through'))
    result = {'type': 'timer', 'login': login, 'date': day, 'at': now,
              'base': report.get('accounted_through'), 'state': 'snapshot',
              'logged_seconds': report.get('logged_seconds'),
              'location_seconds': report.get('attendo_seconds') if report.get('attendo_source') == '42_intra_locations' else None,
              'locked_seconds': report.get('locked_seconds'),
              'daily_seconds': (report.get('attendance_goal') or {}).get('daily_seconds')}
    if day != datetime.fromtimestamp(now, ZONE).date().isoformat() or base is None or not 0 <= now-base <= MAX_AGE:
        result['state'] = 'stale'
        return result
    proof = snapshot.get('live_clock') or {}
    if (not proof.get('active') or not seconds(proof.get('verified_at'))
            or not 0 <= now-proof['verified_at'] <= MAX_AGE
            or not seconds(proof.get('start')) or proof['start'] > base
            or report.get('attendo_source') != '42_intra_locations'
            or not all(seconds(result[k]) for k in ('logged_seconds', 'location_seconds', 'locked_seconds'))):
        result['state'] = 'unverified'
        return result
    try:
        intervals = read(DEFAULT_STATE, login)
        locked = locked_seconds(intervals, [(base, now)], now)
        active_lock = any(a <= now and b is None for a, b in intervals)
    except (OSError, ValueError, TypeError, KeyError):
        result['state'] = 'lock-unavailable'
        return result
    elapsed = max(0, now-base)
    result.update(state='locked' if active_lock else 'running',
                  logged_seconds=result['logged_seconds']+max(0, elapsed-locked),
                  location_seconds=result['location_seconds']+elapsed,
                  locked_seconds=result['locked_seconds']+locked)
    return result
