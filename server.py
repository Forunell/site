"""Serve the portfolio and its optional SQLite-backed statistics."""
import argparse
from collections import deque
import getpass
import hashlib
import hmac
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import threading
import time
from urllib.parse import parse_qs, unquote, urlsplit


ROOT = Path(__file__).resolve().parent
PUBLIC_FILES = {
    'index.html', 'case.html', 'styles.css', 'theme.js', 'profile.js', 'projects.js',
    'app.js', 'statistics.js', 'favicon.svg',
}
ASSETS = ROOT / 'assets'
DOWNLOADS = {'.xlsx', '.csv', '.pdf'}
ASSET_TYPES = DOWNLOADS | {'.webp', '.png', '.jpg', '.jpeg', '.svg'}
DAY = 24 * 60 * 60
RECENT = 5 * 60
SESSION_AGE = 8 * 60 * 60
PERIODS = {'day': DAY, 'week': 7 * DAY, 'all': None}
VISITOR_COOKIE = 'portfolio_browser'
ADMIN_COOKIE = 'portfolio_admin'
TOKEN = re.compile(r'[A-Za-z0-9_-]{43}')


def digest(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


class PortfolioServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, database, password, secure_cookies=False):
        self.database = database
        self.password_hash = digest(password) if password else None
        self.secure_cookies = secure_cookies
        self.failed_logins = deque()
        self.login_lock = threading.Lock()
        self.projects = set(re.findall(r"slug: '([a-z0-9-]+)'", (ROOT / 'projects.js').read_text(encoding='utf-8')))
        database.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(database) as db:
            db.executescript("""
                PRAGMA journal_mode = WAL;
                CREATE TABLE IF NOT EXISTS visitors (id TEXT PRIMARY KEY, seen INTEGER NOT NULL);
                CREATE INDEX IF NOT EXISTS visitor_seen ON visitors (seen);
                CREATE TABLE IF NOT EXISTS events (
                    happened INTEGER NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS event_date ON events (happened);
                CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, expires INTEGER NOT NULL);
            """)
        super().__init__(address, PortfolioHandler)

    def check_password(self, candidate):
        now = time.monotonic()
        with self.login_lock:
            while self.failed_logins and self.failed_logins[0] <= now - 60:
                self.failed_logins.popleft()
            if len(self.failed_logins) >= 12:
                return HTTPStatus.TOO_MANY_REQUESTS
            if self.password_hash and hmac.compare_digest(digest(candidate), self.password_hash):
                return HTTPStatus.NO_CONTENT
            self.failed_logins.append(now)
            return HTTPStatus.UNAUTHORIZED


class PortfolioHandler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, *_):
        # Page statistics are recorded without IP addresses or request bodies.
        pass

    @property
    def path_only(self):
        return unquote(urlsplit(self.path).path)

    def cookie_value(self, name):
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get('Cookie', ''))
        except CookieError:
            return None
        value = jar[name].value if name in jar else ''
        return value if TOKEN.fullmatch(value) else None

    def cookie_header(self, name, value, age):
        secure = '; Secure' if self.server.secure_cookies else ''
        return f'{name}={value}; Max-Age={age}; Path=/; HttpOnly; SameSite=Strict{secure}'

    def headers_for(self, status, content_type, length, cookie=None):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(length))
        self.send_header('Cache-Control', 'no-store' if self.path_only.startswith('/api/') else 'no-cache')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'strict-origin-when-cross-origin')
        self.send_header('Content-Security-Policy', "frame-ancestors 'self'; object-src 'none'; base-uri 'self'")
        if cookie:
            self.send_header('Set-Cookie', cookie)
        self.end_headers()

    def respond(self, status, payload=None, cookie=None):
        body = json.dumps(payload, ensure_ascii=False).encode('utf-8') if payload is not None else b''
        self.headers_for(status, 'application/json; charset=utf-8', len(body), cookie)
        if body and self.command != 'HEAD':
            self.wfile.write(body)

    def read_json(self):
        if self.headers.get('Sec-Fetch-Site') not in (None, 'same-origin'):
            return None
        if self.headers.get_content_type() != 'application/json':
            return None
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 4096:
                return None
            data = json.loads(self.rfile.read(length))
            return data if isinstance(data, dict) else None
        except (ValueError, TimeoutError):
            return None

    def session(self, db):
        token = self.cookie_value(ADMIN_COOKIE)
        if not self.server.password_hash or not token:
            return False
        return db.execute('SELECT 1 FROM sessions WHERE id = ? AND expires > ?',
                          (digest(token), int(time.time()))).fetchone() is not None

    def static_file(self):
        path = self.path_only
        if path == '/':
            path = '/index.html'
        if path.removeprefix('/') in PUBLIC_FILES:
            return ROOT / path.removeprefix('/')
        if not path.startswith('/assets/'):
            return None
        target = (ROOT / path.removeprefix('/')).resolve()
        if target.is_relative_to(ASSETS) and target.suffix.lower() in ASSET_TYPES:
            return target
        return None

    def serve_static(self):
        target = self.static_file()
        if target is None or not target.is_file():
            self.respond(HTTPStatus.NOT_FOUND)
            return
        content_type = mimetypes.guess_type(target.name)[0] or 'application/octet-stream'
        with target.open('rb') as source:
            if self.command == 'GET' and target.suffix.lower() in DOWNLOADS:
                with sqlite3.connect(self.server.database) as db:
                    db.execute('INSERT INTO events VALUES (?, ?, ?)',
                               (int(time.time()), 'download', target.relative_to(ASSETS).as_posix()))
            self.headers_for(HTTPStatus.OK, content_type, target.stat().st_size)
            if self.command == 'GET':
                try:
                    shutil.copyfileobj(source, self.wfile)
                except (BrokenPipeError, ConnectionResetError):
                    pass

    def do_HEAD(self):
        self.serve_static()

    def do_GET(self):
        path = self.path_only
        if path not in ('/api/admin/session', '/api/admin/stats'):
            self.serve_static()
            return
        with sqlite3.connect(self.server.database) as db:
            signed_in = self.session(db)
            if path == '/api/admin/session':
                self.respond(HTTPStatus.OK, {'enabled': bool(self.server.password_hash), 'signedIn': signed_in})
            elif signed_in:
                self.show_stats(db)
            else:
                self.respond(HTTPStatus.UNAUTHORIZED)

    def do_POST(self):
        path = self.path_only
        data = self.read_json()
        if data is None:
            self.respond(HTTPStatus.BAD_REQUEST)
            return
        if path == '/api/visit':
            self.record_visit(data)
        elif path == '/api/admin/login' and self.server.password_hash:
            self.login(data)
        elif path == '/api/admin/logout':
            token = self.cookie_value(ADMIN_COOKIE)
            if token:
                with sqlite3.connect(self.server.database) as db:
                    db.execute('DELETE FROM sessions WHERE id = ?', (digest(token),))
            self.respond(HTTPStatus.NO_CONTENT, cookie=self.cookie_header(ADMIN_COOKIE, '', 0))
        else:
            self.respond(HTTPStatus.NOT_FOUND)

    def record_visit(self, data):
        page = data.get('page')
        event = data.get('event')
        if (not isinstance(page, str) or (page != 'home' and page not in self.server.projects)
                or event not in ('view', 'presence')):
            self.respond(HTTPStatus.BAD_REQUEST)
            return
        now = int(time.time())
        token = self.cookie_value(VISITOR_COOKIE)
        cookie = None
        if not token:
            token = secrets.token_urlsafe(32)
            cookie = self.cookie_header(VISITOR_COOKIE, token, 90 * DAY)
        with sqlite3.connect(self.server.database) as db:
            db.execute("""
                INSERT INTO visitors VALUES (?, ?)
                ON CONFLICT (id) DO UPDATE SET seen = max(visitors.seen, excluded.seen)
            """, (digest(token), now))
            if event == 'view':
                db.execute('INSERT INTO events VALUES (?, ?, ?)', (now, 'view', page))
        self.respond(HTTPStatus.NO_CONTENT, cookie=cookie)

    def login(self, data):
        password = data.get('password')
        if not isinstance(password, str) or not password or len(password) > 512:
            self.respond(HTTPStatus.BAD_REQUEST)
            return
        result = self.server.check_password(password)
        if result != HTTPStatus.NO_CONTENT:
            self.respond(result)
            return
        now = int(time.time())
        token = secrets.token_urlsafe(32)
        old_token = self.cookie_value(ADMIN_COOKIE)
        with sqlite3.connect(self.server.database) as db:
            db.execute('DELETE FROM sessions WHERE expires <= ?', (now,))
            if old_token:
                db.execute('DELETE FROM sessions WHERE id = ?', (digest(old_token),))
            db.execute('INSERT INTO sessions VALUES (?, ?)', (digest(token), now + SESSION_AGE))
        self.respond(HTTPStatus.NO_CONTENT, cookie=self.cookie_header(ADMIN_COOKIE, token, SESSION_AGE))

    def show_stats(self, db):
        period = parse_qs(urlsplit(self.path).query).get('period', ['day'])[0]
        if period not in PERIODS:
            self.respond(HTTPStatus.BAD_REQUEST)
            return
        now = int(time.time())
        since = now - PERIODS[period] if PERIODS[period] is not None else 0
        visitors = db.execute('SELECT count(*) FROM visitors WHERE seen >= ?', (since,)).fetchone()[0]
        active = db.execute('SELECT count(*) FROM visitors WHERE seen >= ?', (now - RECENT,)).fetchone()[0]
        counts = dict(db.execute("""
            SELECT kind, count(*) FROM events WHERE happened >= ? GROUP BY kind
        """, (since,)))
        popular = db.execute("""
            SELECT name, count(*) AS total FROM events
            WHERE kind = 'view' AND name != 'home' AND happened >= ?
            GROUP BY name ORDER BY total DESC, name LIMIT 8
        """, (since,)).fetchall()
        self.respond(HTTPStatus.OK, {
            'visitors': visitors, 'active': active, 'views': counts.get('view', 0),
            'downloads': counts.get('download', 0), 'popular': popular,
        })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=4170)
    parser.add_argument('--bind', default='127.0.0.1')
    parser.add_argument('--database', type=Path, default=ROOT / '.local' / 'portfolio.sqlite3')
    parser.add_argument('--ask-password', action='store_true', help='Read the administrator password without echoing it')
    parser.add_argument('--secure-cookies', action='store_true', help='Require HTTPS for cookies')
    args = parser.parse_args()
    password = getpass.getpass('Administrator password: ') if args.ask_password else os.getenv('PORTFOLIO_ADMIN_PASSWORD')
    with PortfolioServer((args.bind, args.port), args.database, password, args.secure_cookies) as server:
        print(f'Portfolio listening on {args.bind}:{server.server_port}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
