"""Read-only optional official 42 API access; no credentials reach the browser."""
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import stat
import hashlib
import threading
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from zoneinfo import ZoneInfo
import attendo_client
import intra_credentials

ZONE = ZoneInfo('Africa/Casablanca')

class APIError(ValueError):
    pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise APIError('42 API redirect refused.')

def token():
    try:
        managed = intra_credentials.managed_token()
        if managed:
            return managed
    except intra_credentials.CredentialError as error:
        raise APIError(str(error)) from None
    value = os.environ.get('INTRA_API_TOKEN', '').strip()
    if not value:
        path = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'xattendo/intra-token'
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            return None
        except OSError:
            raise APIError('Unable to open the local 42 API token file.') from None
        with os.fdopen(fd, 'r', encoding='utf-8') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise APIError('The local API token file must have mode 600 and be owned by you.')
            try:
                value = stream.read(8193).strip()
            except (OSError, UnicodeError):
                raise APIError('Invalid API token file.') from None
    if not value or len(value) > 8192 or not value.isascii() or any(c.isspace() for c in value):
        raise APIError('Invalid API token.')
    return value

def api_get(path, access, params=None):
    url = 'https://api.intra.42.fr/v2/' + path + ('?' + urlencode(params) if params else '')
    req = Request(url, headers={'Authorization': 'Bearer ' + access, 'Accept': 'application/json',
                                'User-Agent': 'Xattendo/7'})
    try:
        with build_opener(NoRedirect()).open(req, timeout=10) as response:
            raw = response.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise APIError('42 API response too large.')
        return json.loads(raw)
    except HTTPError as error:
        raise APIError({401: 'Renew your expired or invalid 42 API token.',
                        403: '42 API access denied.', 429: '42 API rate limited.'}
                       .get(error.code, f'42 API returned HTTP {error.code}.')) from None
    except (URLError, OSError, UnicodeError, json.JSONDecodeError):
        raise APIError('42 API unavailable or returned invalid data.') from None

def current_login():
    try:
        profile = attendo_client.session_profile()
    except (attendo_client.AttendoError, OSError, ValueError):
        return None
    return (os.environ.get('INTRA_LOGIN') or profile.login) if profile else None

def string(value):
    return value[:160] if isinstance(value, str) else None

def number(value):
    return value if type(value) in (int, float) and math.isfinite(value) else None

def objects(value):
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []

def sanitize_projects(rows):
    result = []
    for row in objects(rows):
        project = row.get('project')
        if not isinstance(project, dict) or not isinstance(project.get('name'), str):
            continue
        validation = row.get('validated?')
        result.append({'id': number(row.get('id')), 'name': string(project['name']),
                       'slug': string(project.get('slug')), 'project_id': number(project.get('id')), 'status': string(row.get('status')),
                       'mark': number(row.get('final_mark')),
                       'marked_at': string(row.get('marked_at')),
                       'created_at': string(row.get('created_at')),
                       'updated_at': string(row.get('updated_at')),
                       'validated': validation if type(validation) is bool else None,
                       'cursus_ids': [n for n in row.get('cursus_ids', []) if type(n) is int]
                       if isinstance(row.get('cursus_ids'), list) else []})
    return result

def fetch_projects(login, access):
    path = 'users/' + quote(login, safe='') + '/projects_users'
    rows, seen = [], set()
    for page in range(1, 21):
        batch = api_get(path, access, {'page[size]': 100, 'page[number]': page})
        if not isinstance(batch, list) or any(not isinstance(row, dict) for row in batch):
            raise APIError('Unexpected 42 project registrations response.')
        new = 0
        for row in batch:
            ident = row.get('id')
            if type(ident) is int:
                if ident in seen:
                    continue
                seen.add(ident)
            rows.append(row)
            new += 1
        if len(batch) < 100:
            return sanitize_projects(rows), True
        if not new:
            break
    return sanitize_projects(rows), False

AVATAR_HOSTS = frozenset(('cdn.intra.42.fr', 'cdn.42.fr', 'images.42network.org',
                          'cdn.42network.org', 'profile.intra.42.fr'))
AVATAR_LIMIT = 5 * 1024 * 1024
AVATAR_TTL = 300
_AVATAR_LOCK = threading.RLock()
_AVATAR_CACHE = None


def allowed_avatar_url(value):
    if not isinstance(value, str) or not value or len(value) > 4096:
        return False
    if any(ord(c) < 33 or ord(c) == 127 for c in value):
        return False
    try:
        url = urlsplit(value)
        return (url.scheme == 'https' and url.hostname in AVATAR_HOSTS
                and url.port in (None, 443) and not url.username and not url.password
                and not url.fragment)
    except ValueError:
        return False


def avatar_candidates(raw):
    image = raw.get('image')
    candidates = []
    if isinstance(image, dict):
        versions = image.get('versions')
        if isinstance(versions, dict):
            candidates.extend(versions.get(k) for k in ('medium', 'small'))
        candidates.append(image.get('link'))
        if isinstance(versions, dict):
            candidates.extend(versions.get(k) for k in ('large', 'micro'))
    elif isinstance(image, str):
        candidates.append(image)
    candidates.append(raw.get('image_url'))
    return list(dict.fromkeys(value for value in candidates if allowed_avatar_url(value)))


def avatar_override(login):
    """Optional account-specific URL configured locally, never in Git."""
    path = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'xattendo/avatar.json'
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'r', encoding='utf-8') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                return None
            raw = json.loads(stream.read(8193))
    except (OSError, ValueError, UnicodeError):
        return None
    if isinstance(raw, dict) and raw.get('login') == login and allowed_avatar_url(raw.get('url')):
        return raw['url']
    return None


def avatar_url(raw):
    candidates = avatar_candidates(raw)
    return candidates[0] if candidates else None


class AvatarRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed_avatar_url(newurl):
            raise APIError('Untrusted avatar redirect refused.')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def image_type(body):
    if body.startswith(b'\xff\xd8\xff'):
        return 'image/jpeg'
    if body.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png'
    if len(body) >= 12 and body[:4] == b'RIFF' and body[8:12] == b'WEBP':
        return 'image/webp'
    if body.startswith((b'GIF87a', b'GIF89a')):
        return 'image/gif'
    return None


def avatar_file(login, kind):
    """Persistent user data, independent of the checkout and current directory."""
    root = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    return root / 'my-42' / 'avatars' / (hashlib.sha256(login.encode()).hexdigest() + '-' + kind + '.image')


def read_avatar_file(login, kind):
    try:
        fd = os.open(avatar_file(login, kind), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                return None
            body = stream.read(AVATAR_LIMIT + 1)
    except OSError:
        return None
    mime = image_type(body)
    return (mime, body) if mime and len(body) <= AVATAR_LIMIT else None


def write_avatar_file(login, kind, body):
    if not body or len(body) > AVATAR_LIMIT or not image_type(body):
        raise APIError('Choose a JPEG, PNG, WebP or GIF image up to 5 MB.')
    target = avatar_file(login, kind)
    try:
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix='.avatar-', dir=target.parent)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(body)
            os.replace(name, target)
        finally:
            if os.path.exists(name):
                os.unlink(name)
    except OSError:
        raise APIError('Unable to save the profile photo in your home data directory.') from None


def avatar_status(login=None):
    login = login or current_login()
    if not login:
        raise APIError('Sign in to your campus account first.')
    return {'login': login, 'uploaded': read_avatar_file(login, 'uploaded') is not None,
            'cached': read_avatar_file(login, 'cached') is not None}


def change_avatar(body=None):
    login = current_login()
    if not login:
        raise APIError('Sign in to your campus account first.')
    with _AVATAR_LOCK:
        if body is not None:
            write_avatar_file(login, 'uploaded', body)
        else:
            try:
                avatar_file(login, 'uploaded').unlink(missing_ok=True)
            except OSError:
                raise APIError('Unable to remove the local profile photo.') from None
    return avatar_status(login)


def remember_avatar(login, result):
    try:
        write_avatar_file(login, 'cached', result[1])
    except APIError:
        pass
    return result


def download_avatar(url):
    if not allowed_avatar_url(url):
        raise APIError('Untrusted avatar URL refused.')
    # The image host never receives the OAuth token or browser session cookies.
    request = Request(url, headers={'Accept': 'image/jpeg,image/png,image/webp,image/gif',
                                    'User-Agent': 'My42/9'})
    try:
        with build_opener(AvatarRedirect()).open(request, timeout=8) as response:
            body = response.read(AVATAR_LIMIT + 1)
        if len(body) > AVATAR_LIMIT:
            raise APIError('Avatar image exceeds the size limit.')
        mime = image_type(body)
        if not mime:
            raise APIError('The avatar server did not return a supported image.')
        return mime, body
    except HTTPError as error:
        raise APIError(f'42 CDN returned HTTP {error.code}.') from None
    except (URLError, OSError, ValueError) as error:
        if isinstance(error, APIError):
            raise
        raise APIError('Unable to download the 42 profile image.') from None


def avatar_data(expected_login):
    """Read only the active account's image; no user-supplied URL is accepted."""
    global _AVATAR_CACHE
    login = current_login()
    if not login or login != expected_login:
        raise APIError('Avatar account is not the active campus account.')
    local = read_avatar_file(login, 'uploaded')
    if local:
        return local
    cached = read_avatar_file(login, 'cached')
    override = avatar_override(login)
    try:
        access = token()
    except APIError:
        access = None
    if not access and not override:
        if cached:
            return cached
        raise APIError('Connect the 42 API or save your profile photo in Settings.')
    key = (login, hashlib.sha256((access or '').encode()).digest(), override)
    with _AVATAR_LOCK:
        if _AVATAR_CACHE and _AVATAR_CACHE[0] == key and _AVATAR_CACHE[1] > time.monotonic():
            return _AVATAR_CACHE[2]
        failures = []
        urls = [override] if override else []
        if access:
            try:
                raw = api_get('users/' + quote(login, safe=''), access)
                if not isinstance(raw, dict) or raw.get('login') != login:
                    raise APIError('42 API avatar profile does not match the active account.')
                urls.extend(url for url in avatar_candidates(raw) if url != override)
            except APIError as error:
                failures.append(str(error))
        for url in urls:
            try:
                result = download_avatar(url)
            except APIError as error:
                failures.append(str(error))
                continue
            _AVATAR_CACHE = (key, time.monotonic() + AVATAR_TTL, result)
            return remember_avatar(login, result)
        if cached:
            return cached
        if any('HTTP 403' in error for error in failures):
            raise APIError('42 CDN returned HTTP 403. Save your own photo in Settings → Profile photo.')
        raise APIError('No available 42 profile image. Save your photo in Settings.')


def sanitize_profile(raw, login):
    if not isinstance(raw, dict) or raw.get('login') != login:
        raise APIError('42 API profile does not match campus account.')
    courses = [{'id': number(c['cursus'].get('id')), 'slug': string(c['cursus'].get('slug')), 'grade': string(c.get('grade')), 'name': string(c['cursus'].get('name')), 'level': number(c.get('level')),
                'end_at': string(c.get('end_at'))}
               for c in objects(raw.get('cursus_users')) if isinstance(c.get('cursus'), dict)]
    projects = sanitize_projects(raw.get('projects_users'))
    return {'login': login, 'name': string(raw.get('displayname')) or login,
            'avatar': avatar_url(raw), 'avatar_urls': avatar_candidates(raw),
            'wallet': number(raw.get('wallet')), 'correction_points': number(raw.get('correction_point')),
            'campuses': [c['name'][:160] for c in objects(raw.get('campus')) if isinstance(c.get('name'), str)],
            'cursus': courses, 'projects': projects,
            'projects_available': isinstance(raw.get('projects_users'), list)}

def profile_data():
    login = current_login()
    data = {'login': login, 'profile': None, 'message': None}
    if not login:
        data['message'] = 'Sign in to your campus account first.'
        return data
    override = avatar_override(login)
    data['avatar_urls'] = [override] if override else []
    data['avatar_local'] = avatar_status(login)
    try:
        access = token()
        if access:
            data['profile'] = sanitize_profile(api_get('users/' + quote(login, safe=''), access), login)
            data['avatar_urls'] = list(dict.fromkeys(data['avatar_urls'] + data['profile']['avatar_urls']))
            try:
                projects, complete = fetch_projects(login, access)
                data['profile']['projects'] = projects
                data['profile']['projects_available'] = True
                if not complete:
                    data['project_message'] = 'Project pagination limit reached; some records may be missing.'
            except APIError as error:
                data['project_message'] = 'Could not refresh project registrations: ' + str(error) + ' Showing embedded profile projects if available.'
        else:
            data['message'] = 'Connect your 42 API application in Settings to load academic details.'
    except APIError as error:
        data['message'] = str(error)
    return data

def evaluation_data():
    login = current_login()
    access = token()
    if not login or not access:
        raise APIError('Connect your 42 API application to view evaluations.')
    batch = api_get('users/' + quote(login, safe='') + '/scale_teams/as_corrected', access,
                    {'page[size]': 15, 'page[number]': 1})
    if not isinstance(batch, list):
        raise APIError('Unexpected evaluation response.')
    rows = []
    for item in objects(batch):
        team = item.get('team')
        team = team if isinstance(team, dict) else {}
        rows.append({'id': number(item.get('id')),
                     'project_id': number(team.get('project_id')),
                     'team_name': string(team.get('name')),
                     'begin_at': string(item.get('begin_at')),
                     'filled_at': string(item.get('filled_at')),
                     'mark': number(item.get('final_mark'))})
    return {'login': login, 'evaluations': rows, 'complete': len(batch) < 15}


def python_project(project):
    return 'python' in (str(project.get('name') or '') + ' ' + str(project.get('slug') or '')).lower()


def python_entry(project):
    # Only the Piscine entry project can establish a registration window.
    # Module session flags are not evidence that the Piscine is accepting students.
    name = str(project.get('name') or '').strip().lower()
    slug = str(project.get('slug') or '').strip().lower()
    return name in ('python for data science', 'python piscine', 'piscine python', 'piscine python for data science') or slug in ('python-for-data-science', 'python-piscine', 'piscine-python', 'piscine-python-for-data-science')


def project_availability(project, cursus_id, campus_ids, now=None):
    """Conservative session-window evidence, not a personal eligibility check."""
    now = now or datetime.now(timezone.utc)
    candidates = []
    is_python = python_project(project)
    if is_python and not python_entry(project):
        return 'unknown'
    for session in objects(project.get('project_sessions')):
        campus, cursus = session.get('campus_id'), session.get('cursus_id')
        if 'campus_id' not in session or 'cursus_id' not in session:
            continue
        if campus is not None and campus not in campus_ids:
            continue
        if cursus is not None and cursus != cursus_id:
            continue
        flag = session.get('is_subscriptable')
        if type(flag) is not bool:
            continue
        start, end = timestamp(session.get('begin_at')), timestamp(session.get('end_at'))
        if (session.get('begin_at') is not None and start is None
                or session.get('end_at') is not None and end is None):
            continue
        rank = (int(campus is not None), int(cursus is not None))
        if not flag or (start is not None and now < start) or (end is not None and now >= end):
            state = 'closed'
        elif start is None or end is None or rank != (1, 1):
            state = 'unknown'
        elif start >= end:
            state = 'unknown'
        else:
            state = 'open'
        candidates.append((rank, state))
    if not candidates:
        return 'unknown'
    rank = max(r for r, _ in candidates)
    states = {state for r, state in candidates if r == rank}
    if len(states) != 1:
        return 'unknown'
    return states.pop()


def catalog_data(cursus_id):
    login = current_login()
    access = token()
    if not login or not access:
        raise APIError('Connect your 42 API application and sign in first.')
    raw = api_get('users/' + quote(login, safe=''), access)
    p = sanitize_profile(raw, login)
    if not any(c['id'] == cursus_id for c in p['cursus']):
        raise APIError('This cursus is not present in your 42 profile.')
    campuses = [c['id'] for c in objects(raw.get('campus')) if type(c.get('id')) is int]
    primary = [c['campus_id'] for c in objects(raw.get('campus_users'))
               if c.get('is_primary') is True and type(c.get('campus_id')) is int]
    campus_ids = primary or campuses
    rows, seen = [], set()
    complete = False
    page_size = 10
    for page in range(1, 31):
        batch = api_get(f'cursus/{cursus_id}/projects', access,
                        {'page[size]': page_size, 'page[number]': page})
        if not isinstance(batch, list):
            raise APIError('Unexpected 42 project catalog response.')
        new = 0
        for project in objects(batch):
            ident = project.get('id')
            if type(ident) is not int or ident in seen or not isinstance(project.get('name'), str):
                continue
            seen.add(ident)
            new += 1
            rows.append({'id': ident, 'name': string(project['name']),
                         'slug': string(project.get('slug')),
                         'availability': project_availability(project, cursus_id, campus_ids),
                         'python_entry': python_entry(project)})
        if len(batch) < page_size:
            complete = True
            break
        if not new:
            break
    return {'login': login, 'cursus_id': cursus_id, 'projects': rows, 'complete': complete,
            'note': 'Open means an enabled, dated session matches your campus and cursus; personal eligibility is not verified. Python modules do not establish Piscine registration. Unknown does not mean closed.'}


def day_bounds(day):
    return (datetime.combine(day, datetime.min.time(), ZONE),
            datetime.combine(day + timedelta(days=1), datetime.min.time(), ZONE))

def timestamp(value):
    try:
        t = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return t if t.tzinfo is not None else None
    except (AttributeError, ValueError, TypeError):
        return None

def clip_sessions(rows, day, now=None):
    start, end = day_bounds(day)
    now = now or datetime.now(timezone.utc)
    cutoff = min(end.timestamp(), now.timestamp())
    result = []
    for row in objects(rows):
        a = timestamp(row.get('begin_at'))
        b = timestamp(row.get('end_at')) if row.get('end_at') is not None else now
        if a is None or b is None:
            continue
        lo, hi = max(a.timestamp(), start.timestamp()), min(b.timestamp(), cutoff)
        if hi <= lo:
            continue
        result.append({'start': datetime.fromtimestamp(lo, ZONE).isoformat(),
                       'end': datetime.fromtimestamp(hi, ZONE).isoformat(),
                       'host': string(row.get('host')),
                       'ongoing': row.get('end_at') is None and hi == cutoff and cutoff < end.timestamp()})
    return sorted(result, key=lambda item: item['start'])

def locations(day, login):
    access = token()
    if not access or not login:
        return None, 'Exact campus sessions require an authorized 42 API token and signed-in campus account.'
    start, end = day_bounds(day)
    low = (start - timedelta(days=7)).astimezone(timezone.utc).isoformat()
    high = end.astimezone(timezone.utc).isoformat()
    rows = []
    truncated = True
    for page in range(1, 6):
        batch = api_get('users/' + quote(login, safe='') + '/locations', access,
                        {'range[begin_at]': low + ',' + high, 'sort': '-begin_at',
                         'page[size]': 100, 'page[number]': page})
        if not isinstance(batch, list):
            raise APIError('Unexpected 42 locations response.')
        rows.extend(batch)
        if len(batch) < 100:
            truncated = False
            break
    note = 'Location intervals use a seven-day start lookback. Unknown gaps are not verified absences.'
    if truncated:
        note += ' API page limit reached; records may be incomplete.'
    return clip_sessions(rows, day), note
