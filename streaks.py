"""Per-account streak history, based on recorded Attendo days."""
from datetime import date, datetime, timedelta
import json
import math
from zoneinfo import ZoneInfo
from attendance_archive import connection, valid_hours

ZONE = ZoneInfo('Africa/Casablanca')
MILESTONES = (3, 7, 14, 30, 60, 100, 365)
DEFAULT = {'minimum': 4, 'goal': 6.5, 'rest': [], 'holidays': []}

def day_now():
    return datetime.now(ZONE).date()

def rules(value):
    if not isinstance(value, dict):
        raise ValueError('Invalid streak settings.')
    minimum, goal = value.get('minimum'), value.get('goal')
    rest, holidays = value.get('rest'), value.get('holidays')
    if not all(type(n) in (float, int) and math.isfinite(n) and 0.5 <= n <= 24 for n in (minimum, goal)) or goal < minimum:
        raise ValueError('Choose a minimum and goal between 0.5 and 24 hours; goal must be at least the minimum.')
    if not isinstance(rest, list) or len(rest) > 6 or any(type(n) is not int or not 0 <= n <= 6 for n in rest):
        raise ValueError('Choose up to six weekly rest days.')
    if not isinstance(holidays, list) or len(holidays) > 100:
        raise ValueError('Choose up to 100 holiday dates.')
    try:
        if any(not isinstance(d, str) or date.fromisoformat(d).isoformat() != d for d in holidays):
            raise ValueError()
    except (TypeError, ValueError):
        raise ValueError('Holiday dates must use YYYY-MM-DD.') from None
    return {'minimum': minimum, 'goal': goal, 'rest': sorted(set(rest)), 'holidays': sorted(set(holidays))}

def schema(db):
    db.execute('CREATE TABLE IF NOT EXISTS streak_rules (login TEXT PRIMARY KEY, settings TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS streak_days (login TEXT NOT NULL, day TEXT NOT NULL, hours REAL NOT NULL, PRIMARY KEY(login,day))')
    db.execute('CREATE TABLE IF NOT EXISTS streak_awards (login TEXT NOT NULL, milestone INTEGER NOT NULL, earned TEXT NOT NULL, PRIMARY KEY(login,milestone))')
    db.execute('CREATE TABLE IF NOT EXISTS streak_periods (login TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL, success INTEGER NOT NULL, PRIMARY KEY(login,start,end))')

def get_rules(db, login):
    row = db.execute('SELECT settings FROM streak_rules WHERE login=?',(login,)).fetchone()
    return rules(json.loads(row[0])) if row else dict(DEFAULT)

def capture(db, login, report, today):
    if not isinstance(report, dict) or report.get('username') != login:
        return
    records = {}
    def add(d, h):
        try:
            if date.fromisoformat(d).isoformat() == d and date.fromisoformat(d) <= today and valid_hours(h):
                records[d] = h
        except (TypeError, ValueError):
            pass
    for period in report.get('attendance_periods') or []:
        for row in period.get('days') or []:
            if row.get('counted') is True or (valid_hours(row.get('hours')) and row['hours'] > 0):
                add(row.get('date'),row.get('hours'))
        # Completed period only, using the goal provided by this report.
        target = (report.get('attendance_goal') or {}).get('target_seconds')
        if type(target) in (int,float) and math.isfinite(target) and target > 0 and period.get('label') == 'Previous period' and sum(x.get('counted') is True for x in period.get('days') or []) >= 7:
            a,b,total = str(period.get('start',''))[:10],str(period.get('end',''))[:10],period.get('total')
            try:
                if date.fromisoformat(a) <= date.fromisoformat(b) <= today and type(total) in (int,float) and math.isfinite(total) and total >= 0:
                    db.execute('INSERT OR IGNORE INTO streak_periods VALUES (?,?,?,?)',(login,a,b,int(total*3600>=target)))
            except ValueError:
                pass
    sec = report.get('attendo_recorded_seconds')
    if type(sec) in (int,float) and math.isfinite(sec):
        add(report.get('date'),sec/3600)
    db.executemany('INSERT INTO streak_days VALUES (?,?,?) ON CONFLICT(login,day) DO UPDATE SET hours=excluded.hours WHERE streak_days.hours<>excluded.hours',((login,d,h) for d,h in records.items()))

def calculate(records, today, settings):
    def skipped(d):
        return d.weekday() in settings['rest'] or d.isoformat() in settings['holidays']
    dates = {date.fromisoformat(d): h for d,h in records.items() if valid_hours(h) and date.fromisoformat(d)<=today}
    def stats(threshold):
        run=best=0
        reached={}
        first=min(dates,default=today)
        d=first
        while d<=today:
            h=dates.get(d)
            if h is not None and h>=threshold:
                run+=1
                best=max(best,run)
                for m in MILESTONES:
                    if run>=m and m not in reached:
                        reached[m]=d.isoformat()
            elif not skipped(d) and d!=today:
                run=0
            d+=timedelta(days=1)
        d=today
        if dates.get(d,0)<threshold:
            d-=timedelta(days=1)
        current=0
        pending=False
        while d>=first:
            h=dates.get(d)
            if h is not None and h>=threshold:
                current+=1
            elif not skipped(d):
                pending=h is None
                break
            d-=timedelta(days=1)
        return {'current':current,'best':best,'pending':pending,'reached':reached}
    week=[]
    start=today-timedelta(days=today.weekday())
    for i in range(7):
        d=start+timedelta(days=i)
        h=dates.get(d)
        state='future' if d>today else 'qualified' if h is not None and h>=settings['minimum'] else 'rest' if skipped(d) else 'today' if d==today else 'unknown' if h is None else 'missed'
        week.append({'date':d.isoformat(),'state':state})
    return {'attendance':stats(settings['minimum']),'goal':stats(settings['goal']),'week':week,'today_recorded':dates.get(today),'today_rest':skipped(today),'known_days':len(dates)}

def state(login, report=None, settings=None, clear=False, today=None):
    today=today or day_now()
    with connection() as db:
        schema(db)
        if clear:
            for table in ('streak_days','streak_awards','streak_periods'):
                db.execute('DELETE FROM '+table+' WHERE login=?',(login,))
        if settings is not None:
            settings=rules(settings)
            db.execute('INSERT INTO streak_rules VALUES (?,?) ON CONFLICT(login) DO UPDATE SET settings=excluded.settings',(login,json.dumps(settings)))
        settings=get_rules(db,login)
        capture(db,login,report,today)
        if not clear:
            # Import only already opted-in archive records, not arbitrary browser values.
            enabled=db.execute('SELECT enabled FROM preferences WHERE login=?',(login,)).fetchone()
            if enabled and enabled[0]:
                db.execute('INSERT OR IGNORE INTO streak_days SELECT login,day,hours FROM attendance WHERE login=? AND day<=?',(login,today.isoformat()))
        records=dict(db.execute('SELECT day,hours FROM streak_days WHERE login=? AND day<=?',(login,today.isoformat())))
        result=calculate(records,today,settings)
        db.executemany('INSERT OR IGNORE INTO streak_awards VALUES (?,?,?)',((login,m,d) for m,d in result['attendance']['reached'].items()))
        awards=[{'days':m,'earned':d} for m,d in db.execute('SELECT milestone,earned FROM streak_awards WHERE login=? ORDER BY milestone',(login,))]
        periods=db.execute('SELECT start,end,success FROM streak_periods WHERE login=? ORDER BY end DESC',(login,)).fetchall()
        period_run=0
        last_start=None
        for a,b,success in periods:
            if not success or (last_start is not None and date.fromisoformat(last_start)-date.fromisoformat(b)>timedelta(days=1)):
                break
            period_run+=1
            last_start=a
        result.update(login=login,date=today.isoformat(),settings=settings,awards=awards,period_streak=period_run if periods else None)
        return result
