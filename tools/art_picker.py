#!/usr/bin/env python3
"""
art_picker.py — галерея кандидатов арта для выбора референса.

Как это работает в работе над сайтом:

1. По названию предмета ищем картинки (внешний поиск, например ArtStation:
   `site:artstation.com «Нюка-Кола» Fallout`) — 4–6 кандидатов.
2. Файлы кладутся в `out/art/<alias>/`, рядом `sources.json`:
   {"1.jpg": {"author": "...", "url": "https://...", "title": "..."}}.
3. `python3 tools/art_picker.py` собирает галереи `out/art/<alias>/index.html`
   и общий список `out/art/index.html` — владелец смотрит и говорит номер.
4. Выбранный файл идёт референсом в генерацию своего варианта
   (`generate_image` с images=[ref]): стиль берём, сам арт не копируем.

Галерея ничего не решает сама: выбор — за человеком, номером в чате.

  python3 tools/art_picker.py                 # все папки out/art/*
  python3 tools/art_picker.py --only nyuka-kola
"""
import argparse
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / 'out' / 'art'
EXTS = ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.avif')

CSS = """
*{box-sizing:border-box}
body{margin:0;background:#141414;color:#eee;font:14px/1.45 system-ui,sans-serif}
header{padding:18px 22px 4px}
h1{font-size:20px;margin:0 0 2px}
p.sub{color:#959595;margin:0 0 16px;font-size:12.5px}
a{color:#f0c46a}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:14px;padding:0 22px 26px}
figure{margin:0;background:#1f1f1f;border-radius:10px;overflow:hidden;display:flex;flex-direction:column}
figure img{width:100%;height:210px;object-fit:cover;display:block;background:#000;cursor:zoom-in}
figcaption{padding:9px 11px;font-size:12.5px;color:#c9c9c9}
.num{display:inline-block;min-width:26px;height:26px;line-height:26px;text-align:center;
border-radius:50%;background:#f0c46a;color:#111;font-weight:700;margin-right:8px}
.src{display:block;color:#8b8b8b;font-size:11.5px;margin-top:3px;word-break:break-all}
footer{padding:0 22px 30px;color:#8b8b8b;font-size:12.5px}
"""


def esc(x):
    return html.escape(str(x or ''), quote=True)


def images_for(folder):
    return sorted([p for p in folder.iterdir() if p.suffix.lower() in EXTS], key=lambda p: p.name)


def sources_for(folder):
    f = folder / 'sources.json'
    if not f.exists():
        return {}
    try:
        return json.loads(f.read_text(encoding='utf-8'))
    except Exception:
        return {}


def build_item(folder):
    title = folder.name
    meta = {}
    mf = folder / 'meta.json'
    if mf.exists():
        try:
            meta = json.loads(mf.read_text(encoding='utf-8'))
        except Exception:
            meta = {}
    title = meta.get('title') or title
    sources = sources_for(folder)
    imgs = images_for(folder)
    cards = []
    for i, p in enumerate(imgs, 1):
        s = sources.get(p.name) or {}
        src = s.get('url') or ''
        author = s.get('author') or ''
        line = ' · '.join([x for x in (author, s.get('title') or '') if x])
        cards.append(
            '<figure><a href="%s" target="_blank"><img src="%s" alt="%s" loading="lazy"></a>'
            '<figcaption><span class="num">%d</span>%s'
            '<span class="src">%s</span></figcaption></figure>'
            % (esc(src or p.name), esc(p.name), esc(title), i, esc(line or p.name), esc(src)))
    page = ("<!doctype html><html lang=\"ru\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<title>%s — выбор арта</title><style>%s</style></head><body>"
            "<header><h1>%s — кандидаты</h1><p class=\"sub\">Напишите номер в чате — возьму его "
            "референсом для своего варианта. <a href=\"../index.html\">все предметы</a></p></header>"
            "<div class=\"grid\">%s</div><footer>Чужой арт используется только как референс: "
            "на сайте будет своя генерация.</footer></body></html>"
            % (esc(title), CSS, esc(title), ''.join(cards)))
    (folder / 'index.html').write_text(page, encoding='utf-8')
    return title, len(imgs)


def build_index(items):
    cards = ''.join(
        '<figure><a href="%s/index.html"><img src="%s" alt="%s" loading="lazy"></a>'
        '<figcaption><span class="num">%d</span>%s<span class="src">%d вариант(ов)</span>'
        '</figcaption></figure>' % (esc(a), esc(str(first)), esc(t), i, esc(t), n)
        for i, (a, t, n, first) in enumerate(items, 1))
    page = ("<!doctype html><html lang=\"ru\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<title>Выбор арта</title><style>%s</style></head><body>"
            "<header><h1>Выбор арта</h1><p class=\"sub\">Выберите предмет, посмотрите кандидатов "
            "и напишите номер в чате.</p></header><div class=\"grid\">%s</div>"
            "</body></html>" % (CSS, cards))
    (ART / 'index.html').write_text(page, encoding='utf-8')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', nargs='*')
    args = ap.parse_args()

    if not ART.exists():
        print('нет папки %s — положите туда кандидатов (out/art/<alias>/)' % ART)
        return 1
    items = []
    for folder in sorted(p for p in ART.iterdir() if p.is_dir()):
        if args.only and folder.name not in args.only:
            continue
        imgs = images_for(folder)
        if not imgs:
            continue
        title, n = build_item(folder)
        items.append((folder.name, title, n, imgs[0].name))
    if not items:
        print('кандидатов нет')
        return 1
    build_index(items)
    print('собрано: %d предмет(ов) → out/art/index.html' % len(items))
    for a, t, n, _ in items:
        print('  %-14s %-24s %d вариант(ов)' % (a, t, n))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
