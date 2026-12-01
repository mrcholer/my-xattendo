#!/usr/bin/env python3
"""Loopback-only web dashboard for the existing logged-time calculator."""
import argparse
import configparser
from datetime import date, datetime
from functools import partial
import getpass
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import signal
from pathlib import Path
import subprocess
import sys
import threading
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import attendo_client
import intra_client
import campus_features
import intra_credentials
import attendance_archive
import streaks
import mongo_backup
from rpc_cache import Cache
from live_updates import LiveHub, accept_key
from live_timer import live_timer
from desktop_startup import autostart_path, launch_at_login, set_launch_at_login

ROOT = Path(__file__).resolve().parent
SETTINGS_LOCK = threading.Lock()
RPC_CACHE = Cache()


def command_json(script, args):
    result = subprocess.run([sys.executable, str(ROOT / script), *args],
                            stdin=subprocess.DEVNULL, capture_output=True,
                            text=True, timeout=30, cwd=ROOT)
    if result.returncode:
        raise ValueError(result.stderr.strip() or 'Unable to load attendance data.')
    return json.loads(result.stdout)


def dashboard(day, refresh=False):
    data = {'date': day, 'report': None, 'locks': None, 'errors': []}
    for key, script, args in (
        ('report', 'daily.py', ['--intra', '--once', '--no-collect', '--date', day]),
        ('locks', 'shared_history.py', ['list', '--json', '--date', day]),
    ):
        try:
            if key == 'locks' and data['report']:
                current = next((period for period in data['report'].get('attendance_periods', [])
                                if period['label'] == 'Current period'), None)
                if current:
                    args.extend(['--period', current['start'][:10], current['end'][:10]])
            data[key] = command_json(script, args)
        except (ValueError, OSError, subprocess.TimeoutExpired) as error:
            data['errors'].append(str(error))
    return data


def session_status():
    errors = []
    profile = None
    try:
        profile = attendo_client.session_profile()
        attendo = profile is not None
    except attendo_client.AttendoError as error:
        attendo = None
        errors.append(str(error))
    except OSError:
        attendo = None
        errors.append('Unable to check the Attendo session.')

    # Without an Attendo profile, use the campus workstation login for the Intra lookup.
    try:
        login = os.environ.get('INTRA_LOGIN') or (profile.login if profile else getpass.getuser())
        intra_client.fetch_locations(login)
        intra = True
    except intra_client.IntraSessionError:
        intra = False
    except ValueError as error:
        intra = None
        errors.append(str(error))
    except (OSError, KeyError):
        intra = None
        errors.append('Unable to check the 42 Intra session.')

    active = False if False in (attendo, intra) else attendo and intra
    return {'attendo': attendo, 'intra': intra, 'active': active, 'errors': errors}


def session_details(day):
    start, end = campus_features.day_bounds(day)
    payload = {'date': day.isoformat(), 'start': start.isoformat(), 'end': end.isoformat(),
               'observed_through': min(end, datetime.now(campus_features.ZONE)).isoformat(),
               'locations': None, 'locks': None, 'notes': []}
    try:
        locks = command_json('shared_history.py', ['list', '--json', '--date', day.isoformat()])
        if isinstance(locks.get('periods'), list):
            payload['locks'] = locks['periods']
        payload['notes'].append('Screen-lock history contains observed records only.')
    except (ValueError, OSError, subprocess.TimeoutExpired):
        payload['notes'].append('Observed lock history unavailable.')
    try:
        payload['locations'], note = campus_features.locations(day, campus_features.current_login())
        payload['notes'].append(note)
    except (campus_features.APIError, OverflowError) as error:
        payload['notes'].append(str(error))
    return payload


def cached_session():
    return RPC_CACHE.get(('session',), 5, session_status)


def cached_dashboard(day, refresh=False):
    # Only share a report with clients of the same verified local campus account.
    login = campus_features.current_login()
    if not login:
        return dashboard(day, refresh=refresh)
    data = RPC_CACHE.get(('dashboard', login, day), 12, lambda: dashboard(day, refresh=refresh), force=refresh)
    if isinstance(data.get('report'), dict) and data['report'].get('username') == login:
        try:
            attendance_archive.capture(data)
        except (OSError, ValueError, attendance_archive.sqlite3.Error):
            pass
    return data


def live_rpc(method, params):
    if method == 'session':
        return cached_session()
    if method == 'health':
        return {'pid': os.getpid(), 'cache': RPC_CACHE.stats(), 'clients': LIVE.clients}
    if method not in ('dashboard', 'profile', 'catalog', 'sessions', 'evaluations', 'archive:state', 'archive:set', 'archive:clear', 'archive:history', 'streak:state', 'streak:set', 'streak:clear', 'mongo:state', 'mongo:connect', 'mongo:sync', 'mongo:disconnect'):
        raise ValueError('Unknown live request.')
    if cached_session()['active'] is not True:
        raise ValueError('Sign in to both campus services first.')
    login = campus_features.current_login()
    if not login:
        raise ValueError('Campus identity unavailable.')
    if method == 'mongo:state':
        return mongo_backup.state(login)
    if method == 'mongo:connect':
        return mongo_backup.configure(login, params.get('uri'), params.get('database'))
    if method == 'mongo:sync':
        return mongo_backup.sync_now(login)
    if method == 'mongo:disconnect':
        return mongo_backup.disconnect(login)
    if method == 'streak:state':
        return streaks.state(login)
    if method == 'streak:set':
        return streaks.state(login, settings=streaks.rules(params))
    if method == 'streak:clear':
        return streaks.state(login, clear=True)
    if method == 'archive:state':
        return attendance_archive.state(login)
    if method == 'archive:set':
        return attendance_archive.configure(login, params.get('enabled'))
    if method == 'archive:clear':
        return attendance_archive.clear(login)
    if method == 'archive:history':
        year = params.get('year')
        if type(year) is not int or not 2000 <= year <= 2100:
            raise ValueError('Choose a valid year.')
        return attendance_archive.history(login, year)
    if method == 'profile':
        return RPC_CACHE.get((method, login), 90, campus_features.profile_data, force=params.get('refresh') is True)
    if method == 'evaluations':
        return RPC_CACHE.get((method, login), 90, campus_features.evaluation_data)
    if method == 'catalog':
        cursus = params.get('cursus')
        if type(cursus) is not int or not 0 < cursus < 10**9:
            raise ValueError('Choose a valid cursus.')
        return RPC_CACHE.get((method, login, cursus), 180, lambda: campus_features.catalog_data(cursus))
    try:
        day = date.fromisoformat(params.get('date', ''))
        if day > datetime.now(campus_features.ZONE).date():
            raise ValueError()
    except (TypeError, ValueError, OverflowError):
        raise ValueError('Choose a valid past or current date.') from None
    if method == 'dashboard':
        return cached_dashboard(day.isoformat(), refresh=params.get('refresh') is True)
    return session_details(day)


def live_sample():
    sessions = cached_session()
    day = datetime.now(ZoneInfo('Africa/Casablanca')).date().isoformat()
    data = cached_dashboard(day) if sessions['active'] is True else None
    result = {'type': 'snapshot', 'sessions': sessions, 'dashboard': data}
    report = (data or {}).get('report')
    if isinstance(report, dict) and isinstance(report.get('username'), str):
        try:
            if campus_features.current_login() == report['username']:
                result['streak'] = streaks.state(report['username'], report=report)
                mongo_backup.sync_now(report['username'], automatic=True)
        except (OSError, ValueError, attendance_archive.sqlite3.Error):
            pass
    return result


LIVE = LiveHub(live_sample, tick=live_timer)


class Handler(SimpleHTTPRequestHandler):
    def live_socket(self):
        if not self.intra_local(post=True):
            self.send_error(403)
            return
        key = accept_key(self.headers.get('Sec-WebSocket-Key'))
        connection = {part.strip().lower() for part in self.headers.get('Connection', '').split(',')}
        if (self.headers.get('Upgrade', '').lower() != 'websocket'
                or 'upgrade' not in connection or self.headers.get('Sec-WebSocket-Version') != '13'
                or not key):
            self.send_error(400)
            return
        if not LIVE.subscribe():
            self.send_error(503)
            return
        self.close_connection = True
        try:
            self.wfile.write(b'HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ' + key.encode('ascii') + b'\r\n\r\n')
            self.wfile.flush()
        except OSError:
            LIVE.unsubscribe()
            return
        LIVE.serve(self.connection, live_rpc)

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate, max-age=0')
        self.send_header('Pragma', 'no-cache')
        self.send_header('Expires', '0')
        super().end_headers()

    def send_json(self, payload, status=200):
        body = json.dumps(payload, allow_nan=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def intra_local(self, post=False):
        port = self.server.server_port
        hosts = {f'localhost:{port}', f'127.0.0.1:{port}'}
        if port == 80:
            hosts.update(('localhost', '127.0.0.1'))
        host = self.headers.get('Host')
        if host not in hosts or self.headers.get('Sec-Fetch-Site') == 'cross-site':
            return False
        return not post or self.headers.get('Origin') == 'http://' + host

    def intra_config_post(self):
        if not self.intra_local(post=True):
            self.send_json({'error': 'Open Xattendo on localhost to change API settings.'}, 403)
            return
        if self.headers.get_content_type() != 'application/json':
            self.send_json({'error': 'Expected JSON settings.'}, 415)
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 4096:
                raise ValueError()
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict) or payload.get('action') not in ('connect', 'test', 'disconnect'):
                raise ValueError()
        except (ValueError, UnicodeError):
            self.send_json({'error': 'Invalid API configuration request.'}, 400)
            return
        try:
            action = payload['action']
            if action == 'connect':
                result = intra_credentials.connect(payload.get('uid'), payload.get('secret'))
            elif action == 'disconnect':
                result = intra_credentials.disconnect()
            else:
                if not intra_credentials.managed_token(force=True):
                    raise intra_credentials.CredentialError('Connect a 42 API application first.')
                result = intra_credentials.status()
            RPC_CACHE.clear()
            self.send_json(result)
        except intra_credentials.CredentialError as error:
            self.send_json({'error': str(error)}, 400)

    def avatar_post(self):
        if not self.intra_local(post=True):
            self.send_json({'error': 'Open My 42 on localhost to change your photo.'}, 403)
            return
        try:
            if self.path == '/api/intra/avatar/remove':
                result = campus_features.change_avatar()
            else:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= campus_features.AVATAR_LIMIT:
                    raise ValueError('Choose an image up to 5 MB.')
                if self.headers.get_content_type() not in ('image/jpeg', 'image/png', 'image/webp', 'image/gif', 'application/octet-stream'):
                    raise ValueError('Choose a JPEG, PNG, WebP or GIF image.')
                body = self.rfile.read(length)
                if len(body) != length:
                    raise ValueError('Incomplete upload.')
                result = campus_features.change_avatar(body)
            RPC_CACHE.clear()
            self.send_json(result)
        except ValueError as error:
            self.send_json({'error': str(error)}, 400)
        except OSError:
            self.send_json({'error': 'Unable to save or remove the profile photo.'}, 500)

    def do_POST(self):
        if self.path in ('/api/intra/avatar', '/api/intra/avatar/remove'):
            self.avatar_post()
            return
        if self.path == '/api/intra/config':
            self.intra_config_post()
            return
        if self.path != '/api/settings':
            self.send_error(404)
            return
        port = self.server.server_port
        suffix = f':{port}' if port != 80 else ''
        if self.headers.get('Origin') not in (f'http://localhost{suffix}', f'http://127.0.0.1{suffix}'):
            self.send_json({'error': 'Open xattendo on localhost to change desktop settings.'}, 403)
            return
        if self.headers.get_content_type() != 'application/json':
            self.send_json({'error': 'Expected JSON settings.'}, 415)
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 256:
                raise ValueError('Invalid settings length')
            payload = json.loads(self.rfile.read(length))
            enabled = payload.get('launch_at_login') if isinstance(payload, dict) else None
            if type(enabled) is not bool:
                raise ValueError('Invalid setting')
        except ValueError:
            self.send_json({'error': 'Expected a true or false launch-at-login setting.'}, 400)
            return
        try:
            with SETTINGS_LOCK:
                set_launch_at_login(autostart_path(), enabled, ROOT, sys.executable, port, preserve_command=True)
        except (OSError, ValueError, configparser.Error):
            self.send_json({'error': 'Unable to save the desktop startup setting.'}, 500)
            return
        self.send_json({'launch_at_login': enabled})

    def do_GET(self):
        # Always send current assets even if a browser has an older cached copy.
        for header in ('If-Modified-Since', 'If-None-Match'):
            if header in self.headers:
                del self.headers[header]
        url = urlsplit(self.path)
        if url.path == '/api/live':
            self.live_socket()
        elif url.path == '/api/health':
            body = json.dumps({'pid': os.getpid()}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif url.path == '/api/settings':
            try:
                self.send_json({'launch_at_login': launch_at_login(autostart_path())})
            except (OSError, ValueError, configparser.Error):
                self.send_json({'error': 'Unable to read the desktop startup setting.'}, 500)
        elif url.path == '/api/session':
            payload = session_status()
            self.send_json(payload, 503 if payload['active'] is None else 200)
        elif url.path == '/api/dashboard':
            try:
                today = datetime.now(ZoneInfo('Africa/Casablanca')).date()
                day = date.fromisoformat(parse_qs(url.query).get('date', [today.isoformat()])[0])
                if day > today:
                    raise ValueError('Choose today or a past day.')
                payload, status = dashboard(day.isoformat(), refresh=parse_qs(url.query).get('refresh') == ['1']), 200
            except ValueError as error:
                payload, status = {'error': str(error)}, 400
            body = json.dumps(payload, allow_nan=False).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif url.path == '/api/intra/config':
            if not self.intra_local():
                self.send_json({'error': 'Open Xattendo on localhost.'}, 403)
                return
            try:
                self.send_json(intra_credentials.status())
            except intra_credentials.CredentialError as error:
                self.send_json({'error': str(error)}, 400)
        elif url.path == '/api/intra/avatar/status':
            if not self.intra_local():
                self.send_json({'error': 'Open My 42 on localhost.'}, 403)
                return
            try:
                self.send_json(campus_features.avatar_status())
            except campus_features.APIError as error:
                self.send_json({'error': str(error)}, 400)
        elif url.path == '/api/intra/avatar':
            if not self.intra_local():
                self.send_json({'error': 'Open My 42 on localhost.'}, 403)
                return
            expected = parse_qs(url.query).get('login', [''])[0]
            try:
                mime, body = campus_features.avatar_data(expected)
            except campus_features.APIError as error:
                self.send_json({'error': str(error)}, 404)
                return
            except OSError:
                self.send_json({'error': '42 profile avatar unavailable.'}, 404)
                return
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
            self.end_headers()
            self.wfile.write(body)
        elif url.path == '/api/intra/catalog':
            if not self.intra_local():
                self.send_json({'error': 'Open Xattendo on localhost.'}, 403)
                return
            try:
                raw_id = parse_qs(url.query).get('cursus', [''])[0]
                if not raw_id.isascii() or not raw_id.isdecimal() or len(raw_id) > 9:
                    raise ValueError('Choose a valid cursus.')
                self.send_json(campus_features.catalog_data(int(raw_id)))
            except (ValueError, OSError) as error:
                self.send_json({'error': str(error)}, 400)
        elif url.path in ('/api/intra/profile', '/api/intra/sessions'):
            port = self.server.server_port
            allowed = {f'localhost:{port}', f'127.0.0.1:{port}'}
            if port == 80:
                allowed.update(('localhost', '127.0.0.1'))
            if self.headers.get('Host') not in allowed or self.headers.get('Sec-Fetch-Site') == 'cross-site':
                self.send_json({'error': 'Open Xattendo on localhost.'}, 403)
                return
            if url.path == '/api/intra/profile':
                self.send_json(campus_features.profile_data())
                return
            try:
                day = date.fromisoformat(parse_qs(url.query).get('date', [datetime.now(campus_features.ZONE).date().isoformat()])[0])
                if day > datetime.now(campus_features.ZONE).date():
                    raise ValueError()
                start, end = campus_features.day_bounds(day)
            except (ValueError, OverflowError):
                self.send_json({'error': 'Choose a valid past or current date.'}, 400)
                return
            self.send_json(session_details(day))
        elif url.path in ('/', '/index.html', '/style.css', '/app.js', '/theme.js', '/manifest.webmanifest', '/sw.js', '/icon-192.png', '/icon-512.png', '/icon-maskable.svg', '/campus.js', '/ui.js', '/home.js', '/components/dialog.js', '/components/navigation.js', '/components/analytics.js', '/components/preferences.js', '/components/tools.js', '/components/locks.js', '/components/avatar.js', '/components/live.js', '/components/home.css', '/components/layout.css', '/components/projects.js', '/components/activity.js', '/components/topnav.js', '/components/workspace.css', '/components/studio.js', '/components/archive.js', '/components/studio.css', '/components/sidebar.css', '/components/streaks.js', '/components/streaks.css', '/components/command.js', '/components/command.css', '/components/mongo.js'):
            super().do_GET()
        else:
            self.send_error(404)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=47831)
    args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), partial(Handler, directory=str(ROOT / 'web')))
    from shared_history import HistoryCollector, DEFAULT_HISTORY
    collector = HistoryCollector(DEFAULT_HISTORY, getpass.getuser())
    collector.start()
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown, daemon=True).start())
    print(f'xattendo is running at http://localhost:{args.port}', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        collector.stop()


if __name__ == '__main__':
    main()
