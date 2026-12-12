"""Локальная панель REG_UR. Сеанс модели принадлежит одной вкладке."""
import csv
import json
import secrets
import sys
import threading
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import link
from model import DEFAULTS, Plant, calibrate, tune

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / '.local' / 'records'
TOKEN = secrets.token_hex(24)
FIELDS = 't pv sp cv pos flow up down FeedFlow FeedPressIn FeedPressOut SteamFlow SteamPress StemPos kp ti'.split()
LIMITS = dict(sp=(-315,315), kp=(0.01,5), ti=(1,600), opening=(0,100), level=(-315,315),
              openTime=(1,1000), closeTime=(1,1000), backlash=(0,10), coast=(0,5),
              delay=(0,30), tau=(0.1,120), disturb=(-10,10), dead=(0,100), pulse=(0,10), drain=(0,1))


def settings(values):
    result = {}
    for key, (low, high) in LIMITS.items():
        value = float(values[key])
        if not low <= value <= high:
            raise ValueError(f'{key} вне диапазона {low} … {high}')
        result[key] = value
    manual = values.get('manual')
    if manual is not None and not 0 <= manual <= 100:
        raise ValueError('Ручное задание вне диапазона')
    result.update(manual=manual, enabled=bool(values.get('enabled', True)))
    return result


class Session:
    def __init__(self):
        self.lock = threading.Lock()
        self.plant = None
        self.path = None
        self.replay = []
        self.offset = 0

    def start(self, source, data, config):
        self.path = None
        self.last_tick = None
        self.source = source
        self.plant = Plant(config) if source == 'model' else None
        self.replay = link.parse_csv(data['csv']) if source == 'csv' else []
        self.offset = 0
        self.path = DATA / datetime.now().strftime('%Y%m%d-%H%M%S-%f.csv')

    def sample(self, data, config):
        source = data['source']
        if data.get('reset'):
            self.start(source, data, config)
        if not self.path or source != self.source:
            raise ValueError('Начните новый сеанс')
        count = max(1, min(6000, int(data['count'])))
        if source == 'model':
            rows = [dict(self.plant.step(config), kp=config['kp'], ti=config['ti']) for _ in range(count)]
        elif source == 'csv':
            rows = self.replay[self.offset:self.offset+count]
            self.offset += len(rows)
        else:
            unit, address = int(data['unit']), int(data['address'])
            if source == 'tcp':
                row = link.read_tcp(data['host'], int(data['port']), unit, address)
            elif source == 'rtu':
                row = link.read_rtu(data['device'], int(data['baud']), unit, address)
            else:
                raise ValueError('Выберите источник')
            if self.last_tick is not None and row['t'] < self.last_tick:
                raise ValueError('Счётчик ПЛК сброшен. Начните новый сеанс')
            rows = [] if self.last_tick == row['t'] else [row]
            self.last_tick = row['t']
        if rows:
            with self.path.open('a', encoding='utf-8', newline='') as out:
                writer = csv.DictWriter(out, FIELDS, extrasaction='ignore')
                if out.tell() == 0:
                    writer.writeheader()
                writer.writerows(rows)
        return dict(rows=rows, file=self.path.name, finished=source == 'csv' and self.offset == len(self.replay))


sessions = {}
profiles = DATA / 'profiles.json'
profile_lock = threading.Lock()


def handle(action, data):
    if action == 'init':
        with profile_lock:
            saved = json.loads(profiles.read_text(encoding='utf-8')) if profiles.exists() else {}
        sid = secrets.token_hex(12)
        sessions[sid] = Session()
        return dict(defaults=DEFAULTS, limits=LIMITS, profiles=saved, sid=sid)
    config = settings(data['config'])
    if action == 'save':
        name = data['name'].strip()[:80]
        if not name:
            raise ValueError('Введите название профиля')
        with profile_lock:
            saved = json.loads(profiles.read_text(encoding='utf-8')) if profiles.exists() else {}
            config.update(enabled=True, manual=None)
            saved[name] = dict(config=config, drive=data['drive'], vessel=data['vessel'])
            temp = profiles.with_suffix('.tmp')
            temp.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding='utf-8')
            temp.replace(profiles)
        return saved
    if action == 'sample':
        session = sessions[data['sid']]
        with session.lock:
            return session.sample(data, config)
    if action == 'tune':
        if config['pulse'] < 0.05 or not config['enabled'] or config['manual'] is not None:
            raise ValueError('Включите автомат и задайте длительность импульса от 0,05 с')
        return tune(config)
    if action == 'calibrate':
        return calibrate(config)
    raise ValueError('Неизвестная команда')


class Handler(BaseHTTPRequestHandler):
    def send(self, body, kind):
        self.send_response(200)
        self.send_header('Content-Type', kind)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host') != self.server.address:
            return self.send_error(403)
        if self.path == '/':
            page = (ROOT / 'index.html').read_text(encoding='utf-8')
            return self.send(page.replace('__TOKEN__', TOKEN).encode(), 'text/html; charset=utf-8')
        if self.path in ('/ui.js', '/style.css'):
            kind = 'text/css' if self.path.endswith('css') else 'text/javascript'
            return self.send((ROOT / self.path[1:]).read_bytes(), kind+'; charset=utf-8')
        if self.path.startswith('/records/') and self.path.endswith('.csv'):
            file = DATA / Path(self.path).name
            if file.is_file() and file.resolve().parent == DATA.resolve():
                return self.send(file.read_bytes(), 'text/csv')
        self.send_error(404)

    def do_POST(self):
        if self.headers.get('X-Session') != TOKEN or self.headers.get('Host') != self.server.address:
            return self.send_error(403)
        try:
            size = int(self.headers['Content-Length'])
            if not 0 < size <= 160_000_000:
                raise ValueError('Размер запроса превышает лимит')
            response = handle(self.path[1:], json.loads(self.rfile.read(size)))
            result = json.dumps(response, allow_nan=False)
        except Exception as exc:
            result = json.dumps(dict(error=str(exc) or type(exc).__name__))
        self.send(result.encode(), 'application/json')

    def log_message(self, *args):
        pass


if __name__ == '__main__':
    DATA.mkdir(parents=True, exist_ok=True)
    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        server.address = '127.0.0.1:' + str(server.server_port)
        url = 'http://' + server.address
        print(url, flush=True)
        if '--no-browser' not in sys.argv:
            webbrowser.open(url)
        server.serve_forever()
