#!/usr/bin/env python3
"""
preview_server.py — локальный просмотр собранных страниц (без Joomla).

Отдаёт корень репозитория, поэтому работают относительные ссылки превью
(`/assets/catalog.css`, `/out/vendor/bootstrap.min.css`). На `/` — список
всех превью из `out/*.html` с названиями.

    python3 tools/preview_server.py               # http://0.0.0.0:8123
    python3 tools/preview_server.py --port 9000

Ничего не собирает: сначала `python3 tools/build_drinks.py`
(и/или `python3 tools/build_token_studio.py`).
"""
import argparse
import functools
import http.server
import re
import socketserver
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'out'

HINTS = {
    'preview-drinks.html': 'Напитки: 22 страницы, вёрстка 7+4',
    'token-studio.html': 'Студия токенов: поиск, проверка текста, {…}',
}


def index_html():
    rows = []
    for f in sorted(OUT.glob('*.html')):
        title = f.name
        try:
            m = re.search(r'<title>(.*?)</title>', f.read_text(encoding='utf-8', errors='replace'), re.S)
            if m:
                title = re.sub(r'\s+', ' ', m.group(1)).strip()
        except OSError:
            pass
        hint = HINTS.get(f.name, '')
        rows.append('<li><a href="/out/%s">%s</a>%s</li>'
                    % (f.name, title, ('<span>%s</span>' % hint) if hint else ''))
    if not rows:
        rows.append('<li>пусто — соберите превью: <code>python3 tools/build_drinks.py</code></li>')
    return """<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Превью каталога</title>
<style>
body{margin:0;padding:38px 22px;font:15px/1.6 system-ui,sans-serif;background:#f7f3ec;color:#1c1c1c}
h1{font-size:24px;margin:0 0 4px} p.sub{color:#6b6357;margin:0 0 22px}
ul{list-style:none;padding:0;margin:0;max-width:760px}
li{background:#fff;border:1px solid #e2d9c8;border-radius:8px;padding:14px 16px;margin:0 0 10px}
li a{font-weight:700;color:#8a3b12;text-decoration:none} li a:hover{text-decoration:underline}
li span{display:block;color:#6b6357;font-size:13px}
code{background:#efe8db;padding:1px 5px;border-radius:4px}
</style></head><body>
<h1>Превью каталога</h1>
<p class="sub">Собранные страницы из <code>out/</code>. Пересборка:
<code>python3 tools/build_drinks.py</code>.</p>
<ul>%s</ul></body></html>""" % ''.join(rows)


GALLERY = OUT / 'shots' / 'index.html'       # на «/» — скриншоты, если они есть
FIRST = OUT / 'preview-drinks.html'          # иначе — собранная страница


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        # панель превью открывает корень: если собраны скриншоты — показываем их,
        # иначе собранную страницу; список превью — /previews
        if self.path == '/':
            target = GALLERY if GALLERY.exists() else FIRST
            if target.exists():
                self.send_response(302)
                self.send_header('Location', '/' + target.relative_to(ROOT).as_posix())
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
        if self.path in ('/previews', '/index.html'):
            body = index_html().encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def end_headers(self):
        # превью правится часто — пусть браузер не держит старую копию
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def log_message(self, fmt, *a):
        sys.stderr.write('%s - %s\n' % (self.address_string(), fmt % a))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8123)
    ap.add_argument('--host', default='0.0.0.0')
    args = ap.parse_args()

    if not OUT.exists():
        print('нет папки out/ — сначала соберите превью')
    socketserver.TCPServer.allow_reuse_address = True
    handler = functools.partial(Handler, directory=str(ROOT))
    with socketserver.ThreadingTCPServer((args.host, args.port), handler) as httpd:
        httpd.daemon_threads = True
        print('превью: http://%s:%d/  (корень — %s)' % (args.host, args.port, ROOT))
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
