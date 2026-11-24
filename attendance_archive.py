"""Opt-in per-student local archive of recorded Attendo hours."""
from datetime import date, datetime
import math
import os
from pathlib import Path
import sqlite3
from contextlib import contextmanager
from zoneinfo import ZoneInfo

def path():
    return Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share') / 'my42' / 'attendance.sqlite3'

@contextmanager
def connection():
    db = path()
    db.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(db, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    os.close(fd)
    os.chmod(db, 0o600)
    conn = sqlite3.connect(db, timeout=5)
    try:
        with conn:
            conn.execute('CREATE TABLE IF NOT EXISTS preferences (login TEXT PRIMARY KEY, enabled INTEGER NOT NULL)')
            conn.execute('CREATE TABLE IF NOT EXISTS attendance (login TEXT NOT NULL, day TEXT NOT NULL, hours REAL NOT NULL, PRIMARY KEY(login, day))')
            yield conn
    finally:
        conn.close()

def enabled(conn, login):
    row = conn.execute('SELECT enabled FROM preferences WHERE login=?', (login,)).fetchone()
    return bool(row and row[0])

def state(login):
    with connection() as conn:
        active = enabled(conn, login)
        count = conn.execute('SELECT COUNT(*) FROM attendance WHERE login=?', (login,)).fetchone()[0]
    return {'login': login, 'enabled': active, 'count': count}

def configure(login, value):
    if type(value) is not bool:
        raise ValueError('Choose whether to save local history.')
    with connection() as conn:
        conn.execute('INSERT INTO preferences VALUES (?,?) ON CONFLICT(login) DO UPDATE SET enabled=excluded.enabled', (login, int(value)))
    return state(login)

def clear(login):
    with connection() as conn:
        conn.execute('DELETE FROM attendance WHERE login=?', (login,))
    return state(login)

def valid_hours(hours):
    return type(hours) in (int, float) and math.isfinite(hours) and 0 <= hours <= 24

def capture(data):
    report = (data or {}).get('report')
    if not isinstance(report, dict) or not isinstance(report.get('username'), str):
        return
    login = report['username']
    today = datetime.now(ZoneInfo('Africa/Casablanca')).date()
    records = {}
    def add(day, hours):
        try:
            if date.fromisoformat(day).isoformat() == day and date.fromisoformat(day) <= today and valid_hours(hours):
                records[day] = hours
        except (ValueError, TypeError):
            pass
    for period in report.get('attendance_periods') or []:
        for item in period.get('days') or []:
            if item.get('counted') is True or (valid_hours(item.get('hours')) and item['hours'] > 0):
                add(item.get('date'), item.get('hours'))
    seconds = report.get('attendo_recorded_seconds')
    if type(seconds) in (int, float) and math.isfinite(seconds):
        add(report.get('date'), seconds / 3600)
    with connection() as conn:
        if enabled(conn, login):
            conn.executemany('INSERT INTO attendance VALUES (?,?,?) ON CONFLICT(login,day) DO UPDATE SET hours=excluded.hours WHERE attendance.hours<>excluded.hours',
                             ((login, day, hours) for day, hours in records.items()))

def history(login, year=None):
    with connection() as conn:
        years = [int(r[0]) for r in conn.execute('SELECT DISTINCT substr(day,1,4) FROM attendance WHERE login=? ORDER BY 1 DESC', (login,))]
        rows = []
        if year is not None and enabled(conn, login):
            rows = conn.execute('SELECT day,hours FROM attendance WHERE login=? AND day>=? AND day<=? ORDER BY day', (login, f'{year:04d}-01-01', f'{year:04d}-12-31')).fetchall()
    return {'login': login, 'years': years, 'records': rows}
