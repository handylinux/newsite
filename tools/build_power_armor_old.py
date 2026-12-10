#!/usr/bin/env python3
"""
build_power_armor_old.py — силовая броня из СТАРОГО сайта (SPPB JSON → разметка каталога).

Зачем: по части силовой брони данных PWA нет (Экскаваторная), а на старом сайте
страница есть целиком. Скрипт разбирает JSON конструктора и собирает разметку
того же вида, что делают остальные страницы брони (make_pages/armor.py):
.catalog → .container, page-title, hero-img, part-cell + acard-table,
затем блоки «Добыча полезных ископаемых» и «Модификации системы»
(вкладки по частям + .asp-спойлеры с таблицами .amod).

Ничего не сочиняет: берёт числа, эффекты, перки и тексты из старого JSON.

Запуск:
  python3 tools/build_power_armor_old.py --view-id 448 --article 475
  python3 tools/build_power_armor_old.py --view-id 448 --article 475 --push
"""
import argparse
import gzip
import html
import json
import re
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DUMP = ROOT / 'datacache' / 'sppb_all.jsonl.gz'

def _cred(key: str, default: str = '') -> str:
    """Значение из окружения, иначе из ~/.secrets/joomla.env (файл вне репозитория)."""
    if os.environ.get(key):
        return os.environ[key]
    f = Path.home() / '.secrets' / 'joomla.env'
    if f.is_file():
        for line in f.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if line.startswith(key + '='):
                return line.split('=', 1)[1].strip().strip('"\'')
    return default


SITE = _cred('JOOMLA_SITE', 'https://www.fallout-2d20.ru')
TOKEN = _cred('JOOMLA_TOKEN')     # токен в коде не храним: только env или ~/.secrets/joomla.env
PARTS = ['Шлем', 'Тело', 'Рука', 'Нога']
PART_TITLES = ['ШЛЕМ', 'ТЕЛО', 'РУКИ', 'НОГИ']
MOD_HEAD = ['МОДИФИКАЦИЯ', 'ЭФФЕКТ', 'ЧАСТЬ БРОНИ', 'ВЕС', 'ЦЕНА', 'ПЕРКИ', 'НАВЫК']


# ------------------------------------------------------------------ разбор ---

def load_json(view_id):
    best = ''
    with gzip.open(DUMP, 'rt', encoding='utf-8') as f:
        for line in f:
            r = json.loads(line)
            if r['view_id'] == view_id and len(r['content'] or '') > len(best):
                best = r['content']
    if not best.strip():
        sys.exit('view_id=%s: пусто' % view_id)
    return json.loads(best[best.find('['):])


def plain(x):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', x or '')).replace('&nbsp;', ' ').strip()


def raw_tables(addons_texts):
    """Все «сырые» таблицы из текстовых аддонов (детали брони, таблица лута)."""
    out = []
    for t in addons_texts:
        for tbl in re.findall(r'<table.*?</table>', t, re.S):
            rows = []
            for tr in re.findall(r'<tr.*?</tr>', tbl, re.S):
                cells = [plain(c) for c in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', tr, re.S)]
                if cells:
                    rows.append(cells)
            if rows:
                out.append(rows)
    return out


def collect(secs):
    """Плоский обход JSON: заголовок, картинка, детали, таблица лута, модификации.
    Вложенные строки (аккордеон/вкладки) не разворачиваем отдельно — аддоны
    просто перебираются в порядке документа."""
    data = {'title': '', 'image': '', 'parts': {}, 'texts': [], 'loot': None, 'mods': []}
    raws = []

    def walk(node):
        if isinstance(node, dict):
            st = node.get('settings') if isinstance(node.get('settings'), dict) else {}
            name = node.get('name')
            if name == 'el-heading':
                h = plain(st.get('text') or st.get('title'))
                if h and 'Назад в категорию' not in h and not data['title']:
                    data['title'] = h
            if name == 'el-image' and (st.get('image') or {}).get('src') and not data['image']:
                data['image'] = st['image']['src']
            if isinstance(st.get('text'), str):
                if '<table' in st['text']:
                    raws.append(st['text'])
                else:
                    body = plain(st['text'])
                    if len(body) > 200 and body not in data['texts']:
                        data['texts'].append(body)
            if name == 'table_advanced':
                rows = []
                for r in (st.get('table_advanced_item') or []):
                    cells = [plain((c.get('content') or [{}])[0].get('settings', {}).get('text', ''))
                             for c in (r.get('table_advanced_item') or [])]
                    if cells:
                        rows.append(cells)
                if rows:
                    data['mods'].append(rows)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(secs)

    # детали брони: вертикальные таблицы «ФИЗ. СУ … ЦЕНА», по одной на часть
    cards = []
    for t in raws:
        if 'ФИЗ' not in t or 'ЦЕНА' not in t:
            continue
        rows = []
        for tr in re.findall(r'<tr.*?</tr>', t, re.S):
            cells = [plain(c) for c in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', tr, re.S)]
            if len(cells) >= 2:
                rows.append((cells[0], cells[1]))
        if rows and rows not in [c for c in cards]:
            cards.append(rows)
    for i, rows in enumerate(cards):
        data['parts'][PARTS[i] if i < len(PARTS) else str(i)] = rows

    # таблица лута (D20 / РУДА / ШТУК / ОБРАБОТКА)
    for t in raws:
        if 'D20' in t and 'РУДА' in t:
            rows = []
            for tr in re.findall(r'<tr.*?</tr>', t, re.S):
                cells = [plain(c) for c in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', tr, re.S)]
                if cells:
                    rows.append(cells)
            if rows:
                data['loot'] = rows
                break
    return data


# ------------------------------------------------------------------- вёрстка ---

def acard(rows):
    inner = ''.join('<tr><th>%s</th><td>%s</td></tr>' % (html.escape(a), html.escape(b)) for a, b in rows)
    return '<table class="acard-table">%s</table>' % inner


def amod(head, rows):
    th = ''.join('<th>%s</th>' % html.escape(h) for h in head)
    body = ''
    for r in rows:
        body += '<tr>' + ''.join(
            '<td data-th="%s">%s</td>' % (html.escape(head[i]) if i < len(head) else '', html.escape(v))
            for i, v in enumerate(r)) + '</tr>'
    return ('<div class="tbl-scroll"><table class="amod bt-able"><thead><tr>%s</tr></thead>'
            '<tbody>%s</tbody></table></div>' % (th, body))


def build(data):
    title = data['title'] or 'Силовая броня'
    img = data['image']
    img = '/' + img if img and not img.startswith('/') else img

    out = ['<div class="catalog"><div class="container">']
    # заголовок
    out.append('<div class="row"><div class="col-12"><h2 id="own-title" class="page-title">%s</h2></div></div>'
               % html.escape(title))

    # картинка + комплект
    out.append('<div class="row">')
    if img:
        out.append('<div class="col-12 col-lg-5 hero-img"><img alt="%s" src="%s"></div>'
                   % (html.escape(title), html.escape(img)))
    out.append('<div class="col-12 col-lg-7">')
    out.append('<div class="sec-block"><h3 class="sec">Стандартный комплект</h3><div class="sec-line"></div></div>')
    out.append('<div class="row">')
    for part in PARTS:
        rows = data['parts'].get(part)
        if not rows:
            continue
        out.append('<div class="col-12 col-md-6 part-cell"><h3 class="part-name">%s</h3>%s</div>'
                   % (PART_TITLES[PARTS.index(part)], acard(rows)))
    out.append('</div></div></div>')

    if data['texts']:
        out.append('<div class="row"><div class="col-12 col-lg-8"><p class="descr">%s</p></div></div>'
                   % html.escape(data['texts'][0]))

    # добыча полезных ископаемых
    if data['loot'] or data['texts']:
        head = 'Добыча полезных ископаемых'
        out.append('<div class="sec-block"><h2 class="sec">%s</h2><div class="sec-line"></div></div>' % head)
        out.append('<div class="row">')
        mining = data['texts'][1] if len(data['texts']) > 1 else ''
        if mining:
            out.append('<div class="col-12 col-lg-6"><p class="descr">%s</p></div>' % html.escape(mining))
        if data['loot']:
            head_row = data['loot'][0]
            out.append('<div class="col-12 col-lg-6">%s</div>' % amod(head_row, data['loot'][1:]))
        out.append('</div>')

    # модификации
    mods = [m for m in data['mods'] if m and len(m[0]) >= 7]
    if mods:
        out.append('<div class="sec-block"><h2 class="sec">Модификации системы</h2><div class="sec-line"></div></div>')
        out.append('<div class="atabs-block"><ul class="atabs">')
        for i, part in enumerate(PARTS):
            out.append('<li data-tab="tpsys%d"%s><a href="#">%s</a></li>'
                       % (i, ' class="active"' if i == 0 else '', PART_TITLES[i]))
        out.append('</ul><div class="atab-wrap">')
        for i, part in enumerate(PARTS):
            pane = [m for m in mods if (m[0][2] if len(m[0]) > 2 else '') == part]
            out.append('<div class="atab-pane%s" id="tpsys%d">' % (' active in' if i == 0 else '', i))
            for m in pane:
                name = m[0][0] or '—'
                extra = ''
                for t in data['texts'][2:]:
                    if name.lower() and name.lower() in t.lower():
                        extra += '<p class="descr">%s</p>' % html.escape(t)
                out.append('<div class="asp"><button class="asp-h" type="button">%s'
                           '<span class="asp-caret">&#9656;</span></button>'
                           '<div class="asp-b"><div class="asp-bi">%s%s</div></div></div>'
                           % (html.escape(name), amod(MOD_HEAD, m), extra))
            out.append('</div>')
        out.append('</div></div>')

    out.append('</div></div>')
    return '\n'.join(out)


# --------------------------------------------------------------------- main ---

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--view-id', type=int, required=True)
    ap.add_argument('--article', type=int, help='id материала на новом сайте (для --push)')
    ap.add_argument('--out', default=None)
    ap.add_argument('--push', action='store_true')
    args = ap.parse_args()

    data = collect(load_json(args.view_id))
    print('заголовок :', data['title'])
    print('картинка  :', data['image'])
    print('детали    :', {k: len(v) for k, v in data['parts'].items()})
    print('лут       :', len(data['loot'] or []), 'строк')
    print('модификаций:', len(data['mods']), '| по частям:',
          {p: sum(1 for m in data['mods'] if len(m[0]) > 2 and m[0][2] == p) for p in PARTS})
    print('абзацев   :', len(data['texts']))

    page = build(data)
    out = Path(args.out) if args.out else ROOT / 'out' / 'armor' / ('old-%d.html' % args.view_id)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding='utf-8')
    print('собрано   : %s (%.1f КБ)' % (out, len(page.encode()) / 1024))

    if args.push:
        if not args.article:
            sys.exit('для --push нужен --article')
        sys.path.insert(0, str(ROOT / 'make_pages'))
        from joomla_api import JoomlaAPI
        api = JoomlaAPI(SITE, TOKEN)
        api.update_article(args.article, {'introtext': page})
        print('опубликовано в материал id=%d' % args.article)


if __name__ == '__main__':
    main()
