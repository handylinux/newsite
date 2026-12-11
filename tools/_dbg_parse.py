#!/usr/bin/env python3
"""Разбор «Списка рецептов» (стр. 213–229) книги правил Fallout 2d20.

Вход: uploads/…-213-229.pdf. pdfminer выдаёт готовые ячейки таблиц
(LTTextContainer с bbox), они кэшируются в datacache/book-213-229-cells.json.

Логика:
* заголовок таблицы — ячейки «ПРЕДМЕТ / МАТЕРИАЛЫ / … / РЕДКОСТЬ» на одной высоте;
  по их x0 определяется колонка каждой ячейки (ближайший заголовок);
* строка рецепта = значение в колонке РЕДКОСТЬ (якорь); блок материалов выровнен
  по центру относительно якоря, поэтому ячейка относится к ближайшему якорю;
* в книге счётчик «×N» в ячейке материалов сдвинут на строку вверх относительно
  названия, т.е. ведущий «×N» строки относится к предыдущему материалу;
* капс-ячейки вне полосы строк и подписи прямо над таблицей — раздел/подгруппа.

Выход: overrides/book-recipes.json
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT.parent / 'uploads' / 'Fallout 2d20 Основная книга правил RC1.1 backup-pinkibook-213-229.pdf'
CACHE = ROOT / 'datacache' / 'book-213-229-cells.json'
OUT = ROOT / 'overrides' / 'book-recipes.json'

HEADER_WORDS = {'ПРЕДМЕТ', 'МАТЕРИАЛЫ', 'МАТЕРИАЛОЁМКОСТЬ', 'ПЕРКИ', 'НАВЫК',
                'РЕДКОСТЬ', 'ТИП БРОНИ', 'МОДИФИКАЦИЯ', 'ЭФФЕКТ', 'МАТЕРИАЛ'}
ROLE_BY_HEADER = {'ПРЕДМЕТ': 'name', 'ТИП БРОНИ': 'name', 'МОДИФИКАЦИЯ': 'name',
                  'МАТЕРИАЛЫ': 'mats', 'МАТЕРИАЛ': 'mats', 'МАТЕРИАЛОЁМКОСТЬ': 'complexity',
                  'ПЕРКИ': 'perks', 'НАВЫК': 'skill', 'РЕДКОСТЬ': 'rarity', 'ЭФФЕКТ': 'effect'}
SECTIONS = re.compile(r'ВЕРСТАК|ЛАБОРАТОРИЯ|СТАНЦИЯ|ШПРИЦ|ВЗРЫВЧАТК')
PAGE_JUNK = re.compile(r'^(ВСТУПЛЕНИЕ|ПРАВИЛА|СРАЖЕНИЯ|FALLOUT|\d{1,3})$')

# Материалоёмкость (стр. 213 книги, дословно)
BOOK_MATERIALS = {
    1: [('Обычные материалы', 2)],
    2: [('Обычные материалы', 3)],
    3: [('Обычные материалы', 4), ('Необычные материалы', 2)],
    4: [('Обычные материалы', 5), ('Необычные материалы', 3)],
    5: [('Обычные материалы', 6), ('Необычные материалы', 4), ('Редкие материалы', 2)],
    6: [('Обычные материалы', 7), ('Необычные материалы', 5), ('Редкие материалы', 3)],
    7: [('Обычные материалы', 8), ('Необычные материалы', 6), ('Редкие материалы', 4)],
}


def load_cells():
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding='utf-8'))
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LTTextContainer
    pages = []
    for i, page in enumerate(extract_pages(str(PDF))):
        cells = []
        for el in page:
            if isinstance(el, LTTextContainer):
                t = el.get_text().strip()
                if t:
                    cells.append([round(el.x0, 1), round(el.y0, 1),
                                  round(el.x1, 1), round(el.y1, 1), t])
        pages.append({'page': 213 + i, 'cells': cells})
    CACHE.write_text(json.dumps(pages, ensure_ascii=False), encoding='utf-8')
    return pages


def is_caps(t):
    return t.upper() == t and bool(re.search(r'[А-ЯЁ]{3}', t)) and not re.search(r'[×\d]', t)


def parse_materials(lines):
    """Ячейка материалов → [(название, количество)]. Ведущий «×N» — к предыдущей строке."""
    items = []
    for raw in lines:
        t = re.sub(r'\s+', ' ', raw).strip()
        if not t or t in ('–', '-'):
            continue
        m = re.match(r'^×\s*(\d+)\s*(.*)$', t)
        if m:
            if items:
                items[-1][1] = int(m.group(1))
            t = m.group(2).strip()
            if not t:
                continue
        m = re.match(r'^(.*?)\s*×\s*(\d+)$', t)
        if m:
            items.append([m.group(1).strip(' .,'), int(m.group(2))])
        else:
            items.append([t.strip(' .,'), None])
    return items


def main():
    pages = load_cells()
    recipes = []
    section = subgroup = None

    for pdata in pages:
        page = pdata['page']
        cells = []
        for x0, y0, x1, y1, text in pdata['cells']:
            if y0 > 790 or y0 < 40:  # колонтитулы и навигация
                continue
            lines = [re.sub(r'\s+', ' ', s).strip() for s in text.split('\n')]
            lines = [s for s in lines if s and not PAGE_JUNK.match(s)]
            if lines:
                cells.append({'x0': x0, 'y0': y0, 'x1': x1, 'y1': y1,
                              'cy': (y0 + y1) / 2, 'lines': lines})
        if not cells:
            continue

        # заголовки таблиц на странице
        hdr_rows = []
        for c in cells:
            if len(c['lines']) == 1 and c['lines'][0].upper() in HEADER_WORDS:
                hdr_rows.append(c)
        hdr_groups = {}
        for c in hdr_rows:
            key = next((k for k in hdr_groups if abs(k - c['y0']) < 4), c['y0'])
            hdr_groups.setdefault(key, []).append(c)
        tables = []
        for y, hcs in sorted(hdr_groups.items(), reverse=True):
            hcs = sorted(hcs, key=lambda c: c['x0'])
            roles = [ROLE_BY_HEADER.get(c['lines'][0].upper(), 'other') for c in hcs]
            if 'rarity' not in roles or 'name' not in roles:
                continue
            tables.append({'y': y, 'starts': [c['x0'] for c in hcs], 'roles': roles})
        if not tables:
            continue

        def table_of(c):
            above = [t for t in tables if t['y'] >= c['y0'] - 1]
            if not above:
                return None
            t = max(above, key=lambda t: t['y'])  # ближайший заголовок сверху
            lower = [u['y'] for u in tables if u['y'] < t['y'] - 1]
            if lower and c['y0'] < max(lower):
                return None
            return t

        def col(t, x):
            return min(range(len(t['starts'])), key=lambda k: abs(t['starts'][k] - x))

        # якоря строк: значения колонки РЕДКОСТЬ
        anchors = {}
        for t in tables:
            rc = t['roles'].index('rarity')
            anchors[id(t)] = sorted({round(c['y0'], 1) for c in cells
                                     if table_of(c) is t and col(t, c['x0']) == rc
                                     and abs(c['y0'] - t['y']) > 5
                                     and c['lines'][0] not in ('–', '-')},
                                    reverse=True)

        # события-заголовки
        events = []
        for c in cells:
            txt = ' '.join(c['lines'])
            if not is_caps(txt):
                continue
            if c['lines'][0].upper() in HEADER_WORDS:
                continue
            ys = [y for v in anchors.values() for y in v]
            near = min((abs(c['y0'] - y) for y in ys), default=999)
            nwd = len(txt.split())
            if near <= 9 and nwd <= 2:
                continue  # это значение строки, а не заголовок
            events.append((page, c['y0'], 'section' if SECTIONS.search(txt) else 'subgroup', txt))
        # подписи в обычном регистре прямо над заголовком таблицы
        for c in cells:
            if len(c['lines']) != 1 or is_caps(c['lines'][0]):
                continue
            txt = c['lines'][0]
            nxt = [t['y'] for t in tables if t['y'] < c['y0']]
            if not nxt or c['y0'] - max(nxt) > 34:
                continue
            if len(txt) < 70 and not txt.endswith('.') and txt[0].isupper():
                events.append((page, c['y0'], 'subgroup', txt))
        events.sort(key=lambda e: (e[0], -e[1]))

        # строки
        rows = []
        for t in tables:
            ys = anchors[id(t)]
            if not ys:
                continue
            rc = t['roles'].index('rarity')
            rs = [{'name': [], 'mats': [], 'complexity': None, 'perks': [], 'skill': None,
                   'rarity': None, 'y': y, 'page': page} for y in ys]
            for c in cells:
                if table_of(c) is not t or abs(c['y0'] - t['y']) <= 5:
                    continue
                j = min(range(len(ys)), key=lambda i: abs(ys[i] - c['cy']))
                row = rs[j]
                k = col(t, c['x0'])
                role = t['roles'][k]
                txt = ' '.join(c['lines'])
                if role == 'name':
                    row['name'].append((c['y0'], c['lines']))
                elif role == 'rarity':
                    row['rarity'] = row['rarity'] or txt
                elif role == 'skill':
                    row['skill'] = row['skill'] or txt
                elif role == 'mats':
                    row['mats'].append((c['y0'], c['lines']))
                elif role == 'perks':
                    if re.fullmatch(r'\d+', txt) and row['complexity'] is None:
                        row['complexity'] = int(txt)
                    elif txt not in ('–', '-'):
                        row['perks'].append(txt)
                elif role == 'complexity':
                    if re.fullmatch(r'\d+', txt):
                        row['complexity'] = int(txt)
                    elif re.search(r'×', txt) and re.search(r'\d', txt):
                        row['mats'].append((c['y0'], c['lines']))
                    elif txt not in ('–', '-'):
                        row['perks'].append(txt)
            rows.extend(rs)

        rows.sort(key=lambda r: -r['y'])
        if page in (215,):
            for r in rows[:3]:
                print('ROW', r['y'], 'complexity=', r['complexity'], 'perks=', r['perks'], 'mats=', r['mats'][:2], 'name=', r['name'][:2])
        for row in rows:
            while events and (events[0][0] < page
                              or (events[0][0] == page and events[0][1] > row['y'])):
                _, _, kind, txt = events.pop(0)
                if kind == 'section':
                    section, subgroup = txt, None
                else:
                    subgroup = txt
            name_lines = [l for _, ls in sorted(row['name'], key=lambda p: -p[0]) for l in ls]
            name = re.sub(r'\s+', ' ', ' '.join(name_lines)).strip()
            if not name or not re.search(r'[А-Яа-яЁё]', name):
                continue
            mat_lines = []
            for _, ls in sorted(row['mats'], key=lambda p: -p[0]):
                mat_lines.extend(ls)
            mats = [{'name': n, 'count': c} for n, c in parse_materials(mat_lines)]
            recipes.append({
                'section': section, 'subgroup': subgroup, 'name': name,
                'materials': mats, 'complexity': row['complexity'],
                'perks': row['perks'], 'skill': row['skill'], 'rarity': row['rarity'],
                'page': row['page'],
            })

    result = {
        'source': 'Fallout 2d20 Основная книга правил, гл. ВЫЖИВАНИЕ, «Список рецептов», '
                  'стр. 213–229 (печатные 211–227)',
        'materials_by_complexity': {str(k): [{'name': n, 'count': c} for n, c in v]
                                    for k, v in BOOK_MATERIALS.items()},
        'recipes': recipes,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')

    from collections import Counter, defaultdict
    print(f'записей: {len(recipes)}')
    per = defaultdict(Counter)
    for r in recipes:
        per[r['section']][r['subgroup']] += 1
    for sec, cnt in sorted(per.items(), key=lambda kv: -sum(kv[1].values())):
        print(f"  {sec}: {sum(cnt.values())}")
        for sub, n in cnt.most_common():
            print(f"      {sub}: {n}")
    print('без материалов:', sum(1 for r in recipes if not r['materials']))
    print('без сложности:', sum(1 for r in recipes if not r['complexity']))
    print('без редкости:', sum(1 for r in recipes if not r['rarity']))


if __name__ == '__main__':
    main()
