#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch_cards.py — картинки для карточек витрин с Fallout Wiki (fandom).

Что делает:
  1. берёт список материалов из `out/<раздел>/manifest.json` (alias, title, id);
  2. английские названия — из i18n en-EN companion-репозитория (repo_dir/F2D20_REPO)
     или из `datacache/consumables-*`; русские — из нашего manifest;
  3. ищет страницу на `fallout.fandom.com` (MediaWiki API), затем среди файлов
     страницы выбирает **иконку предмета** (а не логотип/карту/арт);
  4. скачивает через `Special:FilePath?width=400`, кладёт на квадрат 240×240
     с прозрачным фоном, сохраняет `art-cache/cards/<alias>.webp`;
  5. пишет отчёт `art-cache/cards-report.csv` и карту `art-cache/cards-map.json`
     (алиас → файл + страница-источник). Карта — то, что правится руками:
     впишите свой `page`/`file`, и повторный прогон возьмёт указанное.

Про лицензии: картинки с вики — не наши. Скрипт сохраняет источник в карте,
чтобы в подвале/на странице можно было указать, откуда взят арт.

Запуск:
  python3 tools/fetch_cards.py --category drinks            # все 22 напитка
  python3 tools/fetch_cards.py --category chems --limit 5   # проба
  python3 tools/fetch_cards.py --category all --dry         # только подобрать, не качать
  python3 tools/fetch_cards.py --category drinks --upload   # залить на сайт в images/cards/
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'out'
ART = ROOT / 'art-cache' / 'cards'
REPORT = ROOT / 'art-cache' / 'cards-report.csv'
MAPFILE = ROOT / 'art-cache' / 'cards-map.json'

WIKI_API = 'https://fallout.fandom.com/api.php'
UA = 'f2d20-site-bot/1.0 (site fallout-2d20.ru; card art)'
SIZE = 240
PAUSE = 0.4

# Слова в имени файла, которые означают «не иконка предмета».
BAD_WORDS = ('logo', 'map', 'banner', 'icon_set', 'texture', 'concept', 'sheet',
             'screenshot', 'wallpaper', 'font', 'advert', 'poster', 'sign',
             'infobox', 'nav', 'template', 'placeholder')
# Служебные иконки вики (вес, урон и т. п.) — это не арт предмета.
GENERIC_ICONS = ('iconweight', 'icondamage', 'iconrad', 'iconap', 'iconhp', 'iconfire',
                 'iconcarry', 'iconvalue', 'iconperk', 'iconquest', 'iconachiev')
# Наоборот — признаки того, что это как раз иконка предмета.
GOOD_WORDS = ('icon', 'inv', 'inventory')


def api(params: dict, tries: int = 3) -> dict:
    params = dict(params, format='json')
    url = WIKI_API + '?' + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    # вики иногда отвечает 429/5xx при частых запросах — повторяем с паузой,
    # иначе прогон ложно показывает «нет страницы» и портит отчёт
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(1.5 * (attempt + 1))
    return {}


def norm(s: str) -> str:
    return re.sub(r'[^a-z0-9]', '', (s or '').lower())


def data_files(category: str) -> tuple[Path, Path] | None:
    """Машинные данные и английские подписи для раздела."""
    repo = None
    cfg = ROOT / 'config.json'
    if cfg.is_file():
        p = Path(json.loads(cfg.read_text(encoding='utf-8')).get('repo_dir', ''))
        if p.is_dir():
            repo = p
    if repo is None:
        p = Path(os.environ.get('F2D20_REPO', '/tmp/f2companion'))
        if p.is_dir():
            repo = p
    if repo:
        a = repo / f'modules/fallout/data/consumables/{category}.json'
        b = repo / f'modules/fallout/i18n/en-EN/data/consumables/{category}.json'
        if a.is_file() and b.is_file():
            return a, b
    a = ROOT / f'datacache/consumables/{category}.json'
    b = ROOT / f'datacache/consumables-en/{category}.json'
    return (a, b) if a.is_file() and b.is_file() else None


def english_names(category: str) -> dict:
    files = data_files(category)
    if not files:
        return {}
    _, en_path = files
    return {x['id']: (x.get('name') or '') for x in json.loads(en_path.read_text(encoding='utf-8'))}


def find_page(name: str) -> str | None:
    """Страница на вики по названию предмета."""
    try:
        d = api({'action': 'query', 'list': 'search', 'srsearch': name, 'srlimit': 5, 'srnamespace': 0})
    except Exception:
        return None
    hits = [h['title'] for h in d.get('query', {}).get('search', [])]
    if not hits:
        return None
    key = norm(name)
    # приоритет: точное совпадение, затем «Name (...)», затем первое
    for h in hits:
        if norm(h) == key:
            return h
    for h in hits:
        if norm(h).startswith(key):
            return h
    return hits[0]


def page_files(page: str) -> list[dict]:
    """Файлы страницы с размерами и адресами."""
    try:
        d = api({'action': 'query', 'titles': page, 'prop': 'images', 'imlimit': '100'})
    except Exception:
        return []
    pages = d.get('query', {}).get('pages', {})
    titles = []
    for p in pages.values():
        titles += [i['title'] for i in p.get('images', [])]
    if not titles:
        return []
    out = []
    for chunk in (titles[i:i + 40] for i in range(0, len(titles), 40)):
        try:
            info = api({'action': 'query', 'titles': '|'.join(chunk), 'prop': 'imageinfo',
                        'iiprop': 'url|size|mime'})
        except Exception:
            continue
        for p in info.get('query', {}).get('pages', {}).values():
            ii = (p.get('imageinfo') or [{}])[0]
            if not ii.get('url'):
                continue
            out.append({'title': p.get('title', ''), 'url': ii['url'],
                        'w': ii.get('width', 0), 'h': ii.get('height', 0),
                        'mime': ii.get('mime', '')})
    return out


def score_file(f: dict, item_name: str) -> int:
    low = f['title'].lower()
    stem = norm(Path(f['title']).stem)
    key = norm(item_name)
    score = 0
    if key and stem == key:
        score += 120
    elif key and stem.startswith(key):
        score += 45
    elif key and key in stem:
        score += 25
    elif key and stem.startswith(key[:max(4, len(key) // 2)]):
        score += 10
    if any(g in stem for g in GENERIC_ICONS):
        score -= 90
    if 'icon' in stem and key not in stem:
        score -= 80
    if any(w in low for w in GOOD_WORDS):
        score += 12
    if any(w in low for w in BAD_WORDS):
        score -= 60
    if f['mime'] == 'image/png':
        score += 10
    elif f['mime'] == 'image/webp':
        score += 6
    elif f['mime'] == 'image/jpeg':
        score -= 70          # jpg на этой вики — почти всегда скриншот локации
    if f['w'] and f['h']:
        if min(f['w'], f['h']) < 64:
            score -= 50          # 59x55 — это значок из интерфейса, не арт
        if 24 <= f['w'] <= 900:
            score += 6
        if abs(f['w'] - f['h']) < max(f['w'], 1) * 0.35:
            score += 8          # квадратное — почти всегда иконка
        ratio = f['w'] / f['h'] if f['h'] else 0
        if ratio > 2.2 or (ratio and ratio < 0.45):
            score -= 25         # вытянутые полосы и панорамы — не арт
    if any(g in stem for g in ('fo3', 'fo4', 'fo76', 'fnv', 'fo2', 'fallout3', 'fallout4', 'fallout76')):
        score += 10             # иконки предметов обычно с префиксом игры
    return score


def search_files(name: str) -> list[dict]:
    """Поиск по файлам вики (namespace 6), когда на странице нет подходящей картинки."""
    try:
        d = api({'action': 'query', 'list': 'search', 'srsearch': name,
                 'srlimit': 8, 'srnamespace': 6})
    except Exception:
        return []
    titles = [h['title'] for h in d.get('query', {}).get('search', [])]
    if not titles:
        return []
    try:
        info = api({'action': 'query', 'titles': '|'.join(titles), 'prop': 'imageinfo',
                    'iiprop': 'url|size|mime'})
    except Exception:
        return []
    out = []
    for p in info.get('query', {}).get('pages', {}).values():
        ii = (p.get('imageinfo') or [{}])[0]
        if not ii.get('url'):
            continue
        out.append({'title': p.get('title', ''), 'url': ii['url'],
                    'w': ii.get('width', 0), 'h': ii.get('height', 0),
                    'mime': ii.get('mime', '')})
    return out


# Приоритет владельца: классика (Fallout 1, 2) → Fallout 4 → New Vegas → Fallout 3 → 76.
# Для каждой игры на вики своя страница предмета: «Jet (Fallout 2)», «Med-X (Fallout 4)» …
# Вариант хема без собственной иконки → берём арт базового предмета.
# Правило владельца: «Психобафф? Значит психо. Баффвинт? Значит баффаут.
# Ментаты ягодные/оранжевые/виноградные — ментаты». Список составлен осознанно,
# по одному предмету; ничего не выводится автоматически из названия.
PARENT = {
    'mentats-orange': 'mentats',
    'mentats-grape': 'mentats',
    'psychobuff': 'psycho',
    'psychotats': 'psycho',
    'psycho-jet': 'psycho',
    'buffjet': 'buffout',
    'ultra-jet': 'jet',
    'jet-fuel': 'jet',
    # дополнено по инфобоксам самой вики (она сама ставит этим предметам иконку
    # базового): Overdrive → Psycho, Calmex → Med-X, Skeeto Spit → Blood pack,
    # Refreshing beverage → Beer
    'overdrive': 'psycho',
    'calmex': 'med-x',
    'skeeto-spit': 'blood-pack',
    'refreshing-beverage': 'beer',
    # по решению владельца: «Картофельный сок» — иконка дынного сока (своего
    # файла на вики нет вообще), «Фьюри» — иконка Психо (на странице только
    # записка-рецепт)
    'potato-juice': 'melon-juice',
    'fury': 'psycho',
}

# Предметы, у которых на вики своя страница с «чужой» иконкой в инфобоксе:
# берём её как есть, без проверки имени файла. Сок смоляники в FO76 рисуется
# иконкой ежевичного сока — другой картинки для него не существует.
PARENT_FILE = {
    'tarberry-juice': 'Tarberry juice',
}

GAME_PRIORITY = (
    ('FO1', '(Fallout)'),
    ('FO2', '(Fallout 2)'),
    ('FO4', '(Fallout 4)'),
    ('FNV', '(Fallout: New Vegas)'),
    ('FO3', '(Fallout 3)'),
    ('FO76', '(Fallout 76)'),
)
GAME_PREFIXES = ('FO76 ', 'FO4 ', 'FO3 ', 'FNV ', 'Fallout4 ', 'Fallout76 ', 'Fallout3 ', 'FO2 ', '')


def infobox_image(page: str, expect: str = '') -> dict | None:
    """Иконка из инфобокса страницы: параметр `image =` в викитексте.

    Именно там лежит картинка предмета для конкретной игры («Chem jet.png» для
    классического Винта, «FO4 Jet.png» для Fallout 4). pageimages для старых
    страниц отдаёт скриншот локации, поэтому берём викитекст.
    """
    try:
        d = api({'action': 'parse', 'page': page, 'prop': 'wikitext', 'section': 0})
        text = d['parse']['wikitext']['*']
    except Exception:
        return None
    m = re.search(r'\|\s*image\d*\s*=\s*([^\n|]+)', text)
    if not m:
        return None
    name = m.group(1).strip()
    name = re.sub(r'^\[\[', '', name)
    name = re.sub(r'^(File|Image):', '', name, flags=re.I)
    name = re.sub(r'\]\]', '', name).split('|')[0].strip()
    if not name:
        return None
    title = f'File:{name}'
    try:
        info = api({'action': 'query', 'titles': title, 'prop': 'imageinfo',
                    'iiprop': 'url|size|mime'})
    except Exception:
        return None
    for p in info.get('query', {}).get('pages', {}).values():
        ii = (p.get('imageinfo') or [{}])[0]
        if ii.get('url'):
            if expect and not name_matches(title, expect):
                return None      # вики подставила иконку «родителя» — не берём
            return {'title': title, 'url': ii['url'], 'w': ii.get('width', 0),
                    'h': ii.get('height', 0), 'mime': ii.get('mime', '')}
    return None


def name_matches(file_title: str, expect: str) -> bool:
    """В имени файла есть все значимые слова предмета.

    «Orange Mentats» требует и orange, и mentats: иначе на вики прилетает иконка
    обычных ментатов, и все варианты выглядят одинаково.
    """
    stem = norm(Path(file_title).stem)
    words = [w for w in re.split(r'[^a-zA-Z0-9]+', expect.lower()) if len(w) >= 3]
    if not words:
        return True
    if len(words) == 1:
        return words[0] in stem or stem in words[0] or stem.startswith(words[0][:max(4, len(words[0]) - 2)])
    return all(w in stem for w in words)


def page_image(page: str, expect: str = '') -> dict | None:
    """Главная картинка страницы предмета (в инфобоксе — иконка этой игры)."""
    try:
        d = api({'action': 'query', 'titles': page, 'prop': 'pageimages',
                 'piprop': 'original|thumbnail', 'pithumbsize': 400, 'redirects': 1})
    except Exception:
        return None
    for p in d.get('query', {}).get('pages', {}).values():
        if 'missing' in p:
            continue
        src = (p.get('original') or {}).get('source') or (p.get('thumbnail') or {}).get('source')
        if src:
            if expect and not name_matches(urllib.parse.unquote(src.rsplit('/', 1)[-1]), expect):
                return None
            return {'title': f"{p['title']} (инфобокс)", 'url': src, 'w': 0, 'h': 0, 'mime': 'image/png'}
    return None


def page_exists(titles: list[str]) -> dict:
    """Какие страницы существуют: {заголовок: True}."""
    out = {}
    for chunk in (titles[i:i + 45] for i in range(0, len(titles), 45)):
        try:
            d = api({'action': 'query', 'titles': '|'.join(chunk), 'redirects': 1})
        except Exception:
            continue
        for p in d.get('query', {}).get('pages', {}).values():
            if 'missing' not in p:
                out[p['title']] = True
    return out


def by_game(name: str) -> tuple[str, dict] | None:
    """Первая (по приоритету игр) страница предмета с картинкой."""
    variants = {name, name.replace('-', ' '), name.replace('-', '')}
    candidates = []
    for game, suffix in GAME_PRIORITY:
        for v in variants:
            candidates.append((game, f'{v} {suffix}'))
    existing = page_exists([t for _, t in candidates])
    for game, title in candidates:
        if title in existing:
            img = infobox_image(title, name) or page_image(title, name)
            if img:
                return game, img
    return None


def probe_files(name: str) -> list[dict]:
    """Прямая проверка имени файла: File:FO4 Fury.png, File:FO3 Fury.png и т. д.

    Точнее поиска: если на вики есть иконка с каноническим именем, попадание
    почти гарантировано. Возвращает найденные файлы в порядке приоритета.
    """
    titles = []
    raw = {name, name.replace('-', ' '), name.replace(' ', ''), name.replace('-', '')}
    variants = set()
    for v in raw:
        variants.update({v, v.lower(), v.title(), v[:1].upper() + v[1:].lower()})
        # «Nuka-Cola» → «Nuka Cola», «Med-X» → «MedX»
        variants.update({v.replace('-', ' '), v.replace('-', '')})
    variants = {v for v in variants if v}
    for v in variants:
        for pre in GAME_PREFIXES:
            titles.append(f'File:{pre}{v}.png')
            titles.append(f'File:{pre}{v} (Fallout 4).png')
    titles = list(dict.fromkeys(titles))
    found = []
    for chunk in (titles[i:i + 45] for i in range(0, len(titles), 45)):
        try:
            d = api({'action': 'query', 'titles': '|'.join(chunk),
                     'prop': 'imageinfo', 'iiprop': 'url|size|mime'})
        except Exception:
            continue
        pages = d.get('query', {}).get('pages', {})
        for p in pages.values():
            ii = (p.get('imageinfo') or [{}])[0]
            if not ii.get('url'):
                continue
            found.append({'title': p['title'], 'url': ii['url'], 'w': ii.get('width', 0),
                          'h': ii.get('height', 0), 'mime': ii.get('mime', '')})
    order = {t: i for i, t in enumerate(titles)}
    found.sort(key=lambda f: order.get(f['title'], 999))
    return found


def download(url: str) -> bytes:
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def to_card(raw: bytes, size: int = SIZE) -> bytes:
    """Холст 240×240, предмет вписан в бокс 150×200 — один «вес» у всех.

    Разные спрайты приходят с разным количеством прозрачных полей: бутылка
    занимает 55×186, банка ментолов — 198×206. Если вписывать по длинной стороне,
    банка на карточке выглядит вдвое крупнее бутылки («дынный сок крупно, пиво
    нормально»). Поэтому предмет вписывается в прямоугольник 150×200 внутри
    холста:
      • узкое и высокое (бутылка, шприц) упирается в 200 по высоте — как раньше;
      • широкое (банка, пакет крови) упирается в 150 по ширине и выходит мельче.
    Прозрачные поля обрезаются по альфе до вписывания, чтобы «воздух» исходника
    не влиял. Пиксель-арт классики (≤96 px) поднимаем целым множителем с NEAREST.
    """
    im = Image.open(io.BytesIO(raw)).convert('RGBA')
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)

    box_w, box_h = int(size * 0.625), int(size * 0.833)   # 150 × 200
    k = min(box_w / im.width, box_h / im.height)

    if k < 1:                                    # уменьшаем
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    elif k > 1:                                  # увеличиваем
        if max(im.size) <= 96:                   # классика: целый множитель + NEAREST
            step = max(2, int(k))
            im = im.resize((im.width * step, im.height * step), Image.NEAREST)
            k2 = min(box_w / im.width, box_h / im.height)
            if k2 < 1:
                im = im.resize((max(1, round(im.width * k2)), max(1, round(im.height * k2))), Image.LANCZOS)
        else:
            im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)

    canvas = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    # по вертикали — прижимаем к низу бокса: предметы «стоят» на одной линии
    canvas.paste(im, ((size - im.width) // 2, (size - im.height) // 2), im)
    buf = io.BytesIO()
    canvas.save(buf, 'WEBP', quality=92, method=6)
    return buf.getvalue()


def upload_to_site(files: list[Path]) -> None:
    """Залить webp на сайт в images/cards/ (через tools/server.sh)."""
    for f in files:
        subprocess.run([str(ROOT / 'tools' / 'server.sh'), 'put', str(f),
                        f'/home/c54016/fallout2d20.na4u.ru/www/images/cards/{f.name}'],
                       check=False)
    subprocess.run([str(ROOT / 'tools' / 'server.sh'), 'ssh',
                    'chmod 644 /home/c54016/fallout2d20.na4u.ru/www/images/cards/*.webp'], check=False)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--category', default='all', choices=['drinks', 'chems', 'all'])
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--size', type=int, default=SIZE)
    ap.add_argument('--dry', action='store_true', help='только подобрать, файлы не писать')
    ap.add_argument('--upload', action='store_true', help='залить готовые webp на сайт')
    args = ap.parse_args()

    cats = ['drinks', 'chems'] if args.category == 'all' else [args.category]
    ART.mkdir(parents=True, exist_ok=True)

    known = {}
    if MAPFILE.is_file():
        known = json.loads(MAPFILE.read_text(encoding='utf-8')).get('map', {})

    rows, mapping, done = [], {}, []
    for cat in cats:
        manifest = OUT / cat / 'manifest.json'
        if not manifest.is_file():
            print(f'нет {manifest} — сначала запустите сборку раздела', file=sys.stderr)
            continue
        en = english_names(cat)
        items = json.loads(manifest.read_text(encoding='utf-8'))
        if args.limit:
            items = items[:args.limit]

        for it in items:
            alias, title, iid = it['alias'], it['title'], it['id']
            name_en = en.get(iid) or title
            entry = known.get(alias, {})
            # из карты берём только то, что человек поправил руками (manual: true)
            manual = entry if entry.get('manual') else {}
            if (ART / f'{alias}.webp').exists() and entry:
                rows.append({'alias': alias, 'item': title, 'id': iid, 'query': name_en,
                             'page': entry.get('page', ''), 'file': f'{alias}.webp',
                             'source': entry.get('source', ''), 'score': '',
                             'status': 'ок, уже есть в кэше'})
                print(f'  = {alias:24} {title:26} уже есть: {alias}.webp')
                continue
            if alias in PARENT:
                rows.append({'alias': alias, 'item': title, 'id': iid, 'query': name_en,
                             'page': '', 'file': '', 'source': '', 'score': '',
                             'status': f'ждёт арт родителя: {PARENT[alias]}'})
                print(f'  … {alias:24} {title:26} своя иконка не ищется (вариант {PARENT[alias]})')
                continue
            if entry.get('skip'):
                rows.append({'alias': alias, 'item': title, 'id': iid, 'query': name_en,
                             'page': '', 'file': '', 'source': '', 'score': '',
                             'status': 'пропущено в карте (skip)'})
                print(f'  – {alias:24} {title:26} пропущено (skip в карте)')
                continue
            page = manual.get('page') or find_page(name_en) or find_page(title)

            row = {'alias': alias, 'item': title, 'id': iid, 'query': name_en,
                   'page': page or '', 'file': '', 'source': '', 'score': '', 'status': ''}
            if not page:
                row['status'] = 'нет страницы'
                rows.append(row)
                print(f'  ✗ {alias:24} {title:26} страница не найдена')
                continue

            files = page_files(page)
            key = norm(name_en)
            if manual.get('file'):
                chosen = next((f for f in files if Path(f['title']).name == manual['file']), None)
                if chosen is None and manual.get('url'):
                    chosen = {'title': manual['file'], 'url': manual['url'], 'w': 0, 'h': 0, 'mime': 'image/png'}
            else:
                def pick(cands):
                    ranked = sorted(cands, key=lambda f: score_file(f, name_en), reverse=True)
                    for f in ranked:
                        stem = norm(Path(f['title']).stem)
                        if key and (key in stem or stem.startswith(key)) and score_file(f, name_en) >= 25:
                            return f
                    return None

                chosen = None
                got = by_game(name_en)
                if got:
                    game, img = got
                    chosen = img
                    row['page'] = f'{name_en} {dict(GAME_PRIORITY)[game]}'
                if chosen is None:
                    chosen = pick(probe_files(name_en))
                if chosen is None:
                    chosen = pick(files)
                if chosen is None:
                    chosen = pick(search_files(name_en))
                if chosen is None and '-diluted' in alias:
                    base = alias.replace('-diluted', '')
                    base_file = ART.parent / 'cards' / f'{base}.webp'
                    if base_file.is_file():
                        chosen = {'title': f'локально: {base}.webp', 'url': f'file://{base_file}',
                                  'w': 0, 'h': 0, 'mime': 'image/webp', 'local': str(base_file)}

            if not chosen:
                row['status'] = 'нет подходящего файла'
                rows.append(row)
                print(f'  ✗ {alias:24} {title:26} файл не выбран ({len(files)} на странице)')
                continue

            row.update(file=Path(chosen['title']).name, source=chosen['url'],
                       score=score_file(chosen, name_en))
            print(f'  {alias:24} {title:26} → {page} / {row["file"]}')

            if args.dry:
                row['status'] = 'подобрано (dry)'
                rows.append(row)
                mapping[alias] = {'file': row['file'], 'page': page, 'source': chosen['url'], 'auto': True}
                time.sleep(PAUSE)
                continue

            try:
                raw = (Path(chosen['local']).read_bytes() if chosen.get('local')
                       else download(chosen['url'] + '?width=400'))
                target = ART / f'{alias}.webp'
                target.write_bytes(to_card(raw, args.size))
                row['status'] = f'ок, {target.stat().st_size} Б'
                done.append(target)
                mapping[alias] = {'file': target.name, 'page': page, 'source': chosen['url'], 'auto': True}
            except Exception as e:
                row['status'] = f'ошибка загрузки: {e}'
            rows.append(row)
            time.sleep(PAUSE)

    # ── варианты без своей иконки получают арт базового предмета ──────────────
    for alias, parent in PARENT.items():
        dst = ART / f'{alias}.webp'
        src = ART / f'{parent}.webp'
        if not src.exists():
            continue
        row = next((r for r in rows if r['alias'] == alias), None)
        if row is None or row['status'].startswith('ок, арт родителя'):
            continue
        if not args.dry:
            shutil.copyfile(src, dst)
        pend = known.get(parent, {})
        row.update({'file': f'{alias}.webp', 'source': pend.get('source', ''),
                    'page': pend.get('page', ''), 'status': f'ок, арт родителя: {parent}'})
        mapping[alias] = {'file': f'{alias}.webp', 'page': pend.get('page', ''),
                          'source': pend.get('source', ''), 'parent': parent, 'manual': True}
        print(f'  ↳ {alias:24} {row["item"]:26} арт родителя: {parent}')

    for alias, page in PARENT_FILE.items():
        dst = ART / f'{alias}.webp'
        row = next((r for r in rows if r['alias'] == alias), None)
        if row is None or row['status'].startswith('ок'):
            continue
        if dst.exists() and not args.dry:
            pend = known.get(alias, {})
            row.update({'file': dst.name, 'source': pend.get('source', ''), 'page': page,
                        'status': 'ок, иконка со страницы вики'})
            mapping[alias] = {'file': dst.name, 'page': page,
                              'source': pend.get('source', ''), 'manual': True}
            print(f'  ↳ {alias:24} {row["item"]:26} иконка уже есть: {dst.name}')
            continue
        img = infobox_image(page) or page_image(page)
        if not img:
            continue
        if not args.dry:
            try:
                dst.write_bytes(to_card(download(img['url'] + '?width=400'), args.size))
            except Exception as e:
                row['status'] = f'ошибка загрузки: {e}'
                continue
        row.update({'file': f'{alias}.webp', 'source': img['url'], 'page': page,
                    'status': 'ок, иконка со страницы вики'})
        mapping[alias] = {'file': f'{alias}.webp', 'page': page, 'source': img['url'], 'manual': True}
        print(f'  ↳ {alias:24} {row["item"]:26} иконка со страницы: {page} / {Path(img["title"]).name}')

    if rows:
        new = not REPORT.is_file()
        with REPORT.open('a' if not new else 'w', encoding='utf-8', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            if new:
                w.writeheader()
            w.writerows(rows)

    if mapping and not args.dry:
        old = json.loads(MAPFILE.read_text(encoding='utf-8')) if MAPFILE.is_file() else {}
        old.setdefault('schema', 'f2d20.cards-map/v1')
        old.setdefault('comment', 'алиас → файл карточки + страница-источник на fallout.fandom.com; правится руками (ключи page/file)')
        old.setdefault('map', {}).update(mapping)
        MAPFILE.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding='utf-8')

    ok = sum(1 for r in rows if r['status'].startswith('ок'))
    print(f'\nготово: {ok} из {len(rows)} | отчёт: {REPORT} | карта: {MAPFILE}')

    if args.upload and done:
        upload_to_site(done)
        print(f'залито на сайт: {len(done)} файлов в images/cards/')


if __name__ == '__main__':
    main()
