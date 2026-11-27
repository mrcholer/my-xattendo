"""Optional Atlas backup of recorded attendance and streak data, per campus account."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import threading
import time
from urllib.parse import urlsplit, parse_qsl, unquote
import uuid

import attendance_archive
import streaks
from desktop_startup import atomic_write

LOCK = threading.RLock()
STATUS = {}
LAST = {}
WORKERS = set()
ROOT = Path(__file__).resolve().parent
OPTIONS = {'retrywrites', 'w', 'appname', 'authsource', 'readpreference', 'replicaset', 'tls', 'ssl'}

def path(login):
    key = hashlib.sha256(login.encode()).hexdigest()
    return Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'my42' / 'mongo' / (key + '.json')

def validate(uri, database):
    if not isinstance(uri, str) or len(uri) > 4096 or not isinstance(database, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,63}', database) or database.lower() in ('admin','local','config'):
        raise ValueError('Enter an Atlas connection URI and a valid application database name.')
    try:
        parsed = urlsplit(uri.strip())
        host = parsed.hostname or ''
        if parsed.scheme != 'mongodb+srv' or not host.endswith('.mongodb.net') or not re.fullmatch(r'[a-z0-9.-]+\.mongodb\.net', host) or parsed.port is not None or parsed.fragment or parsed.path not in ('','/','/'+database):
            raise ValueError()
        if not parsed.username or not parsed.password or '<db_password>' in unquote(parsed.password) or any(c.isspace() for c in uri):
            raise ValueError()
        for key,value in parse_qsl(parsed.query, keep_blank_values=True):
            key=key.lower()
            if key not in OPTIONS or (key in ('tls','ssl') and value.lower()!='true'):
                raise ValueError()
    except (ValueError, TypeError):
        raise ValueError('Use a MongoDB Atlas mongodb+srv URI with your real, URL-encoded password and TLS enabled.') from None
    return uri.strip(),database

def read(login):
    try:
        fd = os.open(path(login), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    with os.fdopen(fd,'r',encoding='utf-8') as f:
        info=os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode & 0o077:
            raise ValueError('MongoDB settings must be owned by you with permissions 600.')
        try:
            cfg=json.loads(f.read(8193))
            validate(cfg['uri'],cfg['database'])
            if not re.fullmatch(r'[0-9a-f]{32}',cfg['backup_id']):
                raise ValueError()
        except (KeyError,TypeError,ValueError):
            raise ValueError('Local MongoDB settings are invalid.') from None
        return cfg

def driver():
    directory=str(ROOT/'.browser-deps')
    if directory not in sys.path:
        sys.path.insert(0,directory)
    try:
        from pymongo import MongoClient
        return MongoClient
    except ImportError:
        raise ValueError('MongoDB driver unavailable. Run make dependencies and restart My 42.') from None

def client(cfg):
    try:
        return driver()(cfg['uri'], tls=True, tlsAllowInvalidCertificates=False, tlsAllowInvalidHostnames=False,
                        serverSelectionTimeoutMS=5000, connectTimeoutMS=5000, socketTimeoutMS=7000, timeoutMS=10000)
    except ValueError:
        raise
    except Exception:
        raise ValueError('MongoDB connection failed. Check your Atlas URI and network access.') from None

def snapshot(login):
    with attendance_archive.connection() as db:
        streaks.schema(db)
        tables={
            'attendance': ('day,hours','day'),
            'streak_days': ('day,hours','day'),
            'streak_awards': ('milestone,earned','milestone'),
            'streak_periods': ('start,end,success','end'),
        }
        result={}
        for table,(columns,order) in tables.items():
            result[table]=[dict(zip(columns.split(','),row)) for row in db.execute('SELECT '+columns+' FROM '+table+' WHERE login=? ORDER BY '+order,(login,))]
        result['streak_settings']=streaks.get_rules(db,login)
        result['archive_enabled']=attendance_archive.enabled(db,login)
        return result

def upload(login,cfg):
    data=snapshot(login)
    driver()
    try:
        with client(cfg) as connection:
            connection.admin.command('ping')
            connection[cfg['database']]['attendance_backups'].replace_one(
                {'_id':cfg['backup_id'],'login':login},
                {'_id':cfg['backup_id'],'login':login,'schema_version':1,'updated_at':datetime.now(timezone.utc),**data},
                upsert=True)
    except Exception:
        raise ValueError('MongoDB backup failed. Check your database user, password, Atlas IP access list and write permissions.') from None
    return len(data['streak_days']),len(data['attendance'])

def state(login):
    with LOCK:
        cfg=read(login)
        status=STATUS.get(login,{})
        return {'login':login,'configured':cfg is not None,'database':cfg['database'] if cfg else 'my42',
                'host':urlsplit(cfg['uri']).hostname if cfg else None,'busy':login in WORKERS,
                'last_sync':status.get('last_sync'),'days':status.get('days'),'archive_days':status.get('archive_days'),
                'error':status.get('error')}

def success(login,counts):
    STATUS[login]={'last_sync':datetime.now(timezone.utc).isoformat(),'days':counts[0],'archive_days':counts[1],'error':None}

def configure(login,uri,database):
    uri,database=validate(uri,database)
    with LOCK:
        if login in WORKERS:
            raise ValueError('A backup is in progress. Try again after it completes.')
        old=read(login)
        same=old and urlsplit(old['uri']).hostname==urlsplit(uri).hostname and old['database']==database
        cfg={'uri':uri,'database':database,'backup_id':old['backup_id'] if same else uuid.uuid4().hex}
        WORKERS.add(login)
    try:
        # Verify a real write before accepting credentials; never return the URI.
        counts=upload(login,cfg)
        with LOCK:
            atomic_write(path(login),json.dumps(cfg),0o600)
            success(login,counts)
            LAST[login]=time.monotonic()
    finally:
        with LOCK:
            WORKERS.discard(login)
    return state(login)

def disconnect(login):
    with LOCK:
        if login in WORKERS:
            raise ValueError('A backup is in progress. Try again after it completes.')
        path(login).unlink(missing_ok=True)
        STATUS.pop(login,None)
        LAST.pop(login,None)
    return state(login)

def sync_now(login, automatic=False):
    with LOCK:
        cfg=read(login)
        if not cfg:
            if automatic:
                return
            raise ValueError('Connect MongoDB first.')
        if login in WORKERS:
            if automatic:
                return
            raise ValueError('A backup is already in progress.')
        if automatic and time.monotonic()-LAST.get(login,-1000)<120:
            return
        WORKERS.add(login)
        LAST[login]=time.monotonic()
    def run():
        try:
            counts=upload(login,cfg)
            with LOCK:
                success(login,counts)
        except Exception:
            with LOCK:
                STATUS[login]={**STATUS.get(login,{}),'error':'Backup failed. Check Atlas connection and permissions.'}
        finally:
            with LOCK:
                WORKERS.discard(login)
    if automatic:
        threading.Thread(target=run,name='my42-mongo-backup',daemon=True).start()
        return
    run()
    return state(login)
