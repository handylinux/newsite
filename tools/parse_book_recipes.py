#!/usr/bin/env python3
"""Разбор «Списка рецептов» (стр. 213–229) книги правил Fallout 2d20.

Вход: uploads/…-213-229.pdf. pdfminer отдаёт для этих таблиц настоящую сетку:
каждая ячейка — отдельный прямоугольник (LTRect) с координатами, текст лежит
внутри. Кэш: datacache/book-213-229-grid.json.

Логика:
* полосы таблицы — уникальные (y0, y1) прямоугольников; полоса с «РЕДКОСТЬ» —
  заголовок, полоса во всю ширину таблицы с текстом капсом — подзаголовок,
  остальные — строка рецепта;
* колонки — по x0 ячеек заголовка, роль колонки — по её названию;
* текст относится к ячейке с наибольшим пересечением прямоугольников.

Выход: overrides/book-recipes.json
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT.parent / 'uploads' / 'Fallout 2d20 Основная книга правил RC1.1 backup-pinkibook-213-229.pdf'
CACHE = ROOT / 'datacache' / 'book-213-229-grid.json'
OUT = ROOT / 'overrides' / 'book-recipes.json'

ROLE_BY_HEADER = {'ПРЕДМЕТ': 'name', 'ТИП БРОНИ': 'name', 'МОДИФИКАЦИЯ': 'name',
                  'МАТЕРИАЛЫ': 'mats', 'МАТЕРИАЛ': 'mats', 'МАТЕРИАЛОЁМКОСТЬ': 'complexity',
                  'ПЕРКИ': 'perks', 'НАВЫК': 'skill', 'РЕДКОСТЬ': 'rarity', 'ЭФФЕКТ': 'effect'}
SECTIONS = re.compile(r'ВЕРСТАК|ЛАБОРАТОРИЯ|СТАНЦИЯ|ШПРИЦ|ВЗРЫВЧАТК')
RARITY = {'Обычная', 'Необычная', 'Редкая', 'Очень редкая', 'Уникальная'}
SKILLS = {'Ремонт', 'Наука', 'Взрывчатка', 'Выживание'}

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


def load_grid():
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding='utf-8'))
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LTTextContainer, LTRect
    pages = []
    for i, page in enumerate(extract_pages(str(PDF))):
        rects, texts = [], []
        for el in page:
            if isinstance(el, LTRect) and el.width > 20 and el.height > 6:
                rects.append([round(el.x0, 1), round(el.y0, 1), round(el.x1, 1), round(el.y1, 1)])
            elif isinstance(el, LTTextContainer):
                t = el.get_text().strip()
                if t:
                    texts.append([round(el.x0, 1), round(el.y0, 1), round(el.x1, 1),
                                  round(el.y1, 1), t])
        pages.append({'page': 213 + i, 'rects': rects, 'texts': texts})
    CACHE.write_text(json.dumps(pages, ensure_ascii=False), encoding='utf-8')
    return pages


def overlap(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return w * h if w > 0 and h > 0 else 0.0


def parse_materials(lines):
    """Строки ячейки материалов → [(название, количество)].

    «×N» закрывает название своего материала, но первая строка ячейки начинается
    выше названия — поэтому ведущий «×N» строки относится к материалу с
    предыдущей строки. Перенос названия даёт строку без «×» или строку со
    строчной буквы в начале.
    """
    items = []

    def add(name, count=None):
        name = re.sub(r'\s+', ' ', name).strip(' .,')
        if name and not re.fullmatch(r'[×–\- ]+', name):
            items.append([name, count])

    pend = ''
    for raw in lines:
        seg = re.sub(r'\s+', ' ', raw).strip()
        if not seg or seg in ('–', '-'):
            continue
        if '×' not in seg:
            pend = (pend + ' ' + seg).strip()
            continue
        while True:
            m = re.match(r'^(.*?)×\s*(\d+)\s*(.*)$', seg)
            if not m:
                break
            left, num, seg = m.group(1).strip(), int(m.group(2)), m.group(3).strip()
            if not left:
                if pend:
                    add(pend, num)
                    pend = ''
            elif left[:1].islower() and pend:
                add(pend + ' ' + left, num)
                pend = ''
            else:
                if pend:
                    add(pend, None)
                    pend = ''
                add(left, num)
        if seg:
            pend = (pend + ' ' + seg).strip()
    if pend:
        add(pend, None)
    # склейка разорванных названий материалов («Обычные» + «Материалы ×1»)
    merged = []
    for it in items:
        if (merged and merged[-1][1] is None
                and merged[-1][0].upper() in ('ОБЫЧНЫЕ', 'НЕОБЫЧНЫЕ', 'РЕДКИЕ')):
            merged[-1] = [merged[-1][0] + ' ' + it[0],
                          it[1] if it[1] is not None else merged[-1][1]]
        else:
            merged.append(it)
    return merged


def main():
    pages = load_grid()
    recipes = []
    section = subgroup = None

    for pdata in pages:
        page = pdata['page']
        rects = [r for r in pdata['rects'] if 40 < r[1] < 790]
        texts = [t for t in pdata['texts'] if 40 < t[1] < 790]
        if not rects:
            continue

        # текст → ячейка с наибольшим пересечением
        cell_text = {i: [] for i in range(len(rects))}
        free = []
        for t in texts:
            cx, cy = (t[0] + t[2]) / 2, (t[1] + t[3]) / 2
            inside = [i for i, r in enumerate(rects)
                      if r[0] <= cx <= r[2] and r[1] <= cy <= r[3]]
            best, best_ov = None, 0.0
            for i, r in enumerate(rects):
                if inside and i not in inside:
                    continue
                ov = overlap(r, t)
                if ov > best_ov:
                    best, best_ov = i, ov
            area = max((t[2] - t[0]) * (t[3] - t[1]), 1.0)
            if best is not None and best_ov > 0.35 * area:
                cell_text[best].append((t[1], t[4]))
            else:
                free.append(t)

        bands = {}
        for i, r in enumerate(rects):
            bands.setdefault((r[1], r[3]), []).append(i)
        band_list = sorted(bands.items(), key=lambda kv: -kv[0][1])  # сверху вниз

        def band_texts(key):
            out = []
            for i in bands[key]:
                out.extend(cell_text[i])
            return [t for _, t in sorted(out, key=lambda p: -p[0])]

        # заголовки таблиц
        table_headers = []
        for key, idxs in band_list:
            txts = band_texts(key)
            joined = ' '.join(txts).upper()
            if 'РЕДКОСТЬ' in joined:
                cols = []
                for i in sorted(idxs, key=lambda i: rects[i][0]):
                    t = ' '.join(x for _, x in cell_text[i])
                    cols.append({'x0': rects[i][0], 'text': re.sub(r'\s+', ' ', t).strip()})
                roles = [ROLE_BY_HEADER.get(c['text'].upper(), 'other') for c in cols]
                if 'rarity' in roles:
                    table_headers.append({'y': key[1], 'cols': cols, 'roles': roles})

        if not table_headers:
            continue
        starts_all = [c['x0'] for h in table_headers for c in h['cols']]

        def header_for(y):
            above = [h for h in table_headers if h['y'] >= y - 1]
            return min(above, key=lambda h: h['y']) if above else None

        def col(h, x):
            return min(range(len(h['cols'])), key=lambda k: abs(h['cols'][k]['x0'] - x))

        events = []
        for t in free:
            txt = re.sub(r'\s+', ' ', t[4].split('\n')[0]).strip()
            if not txt or re.search(r'ПРЕДМЕТ|МАТЕРИАЛ|ПЕРКИ|НАВЫК|РЕДКОСТЬ|ВОЛТ-ТЕК|FALLOUT', txt.upper()):
                continue
            if txt.upper() == txt and re.search(r'[А-ЯЁ]{3}', txt):
                events.append((page, t[3], txt, 'section' if SECTIONS.search(txt) else 'subgroup'))
        page_section = any(e[3] == 'section' for e in events)
        rows = []
        for key, idxs in band_list:
            txts = band_texts(key)
            if not txts:
                continue
            h = header_for(key[1])
            if h and abs(key[1] - h['y']) <= 3:
                continue  # сама строка заголовка
            if not h:
                # над таблицей: только заголовок раздела
                txt = ' '.join(txts)
                if txt.upper() == txt and re.search(r'[А-ЯЁ]{3}', txt):
                    events.append((page, key[1], txt, 'subgroup'))
                continue
            width = max(r[2] for r in rects) - min(r[0] for r in rects)
            full = any(rects[i][2] - rects[i][0] > 0.75 * width for i in idxs)
            txt = ' '.join(txts)
            filled = [i for i in idxs if cell_text[i]]
            if not full and len(filled) <= 2:
                # подзаголовок внутри таблицы: капс в колонке названий
                caps_cell = all(cell_text[i] and ' '.join(x for _, x in cell_text[i]).upper()
                                == ' '.join(x for _, x in cell_text[i]) for i in filled)
                in_name = all(h['roles'][col(h, rects[i][0])] == 'name' for i in filled)
                if filled and caps_cell and in_name:
                    full = True
            looks_heading = (txt.upper() == txt and bool(re.search(r'[А-ЯЁ]{3}', txt))) or \
                (len(txt.split()) <= 3 and not re.search(r'[\d×]', txt))
            if full and looks_heading:
                kind = 'section' if (SECTIONS.search(txt) and not page_section) else 'subgroup'
                events.append((page, key[1], txt, kind))
                continue
            plain = [re.sub(r'\s+', ' ', t).strip() for i in idxs for _, t in cell_text[i]]
            plain = [t for t in plain if t and t not in ('–', '-')]
            if plain and not any(t in RARITY or t in SKILLS or re.fullmatch(r'\d+', t)
                                 or '×' in t for t in plain):
                events.append((page, key[1], ' '.join(plain), 'subgroup'))
                continue
            row = {'page': page, 'y': key[1], 'name': [], 'mats': [], 'complexity': None,
                   'perks': [], 'skill': None, 'rarity': None}
            for i in idxs:
                for ty, t in cell_text[i]:
                    t = re.sub(r'\s+', ' ', t).strip()
                    if not t or t in ('–', '-'):
                        continue
                    role = h['roles'][col(h, rects[i][0])]
                    if re.fullmatch(r'\d+', t):
                        if row['complexity'] is None:
                            row['complexity'] = int(t)
                        else:
                            row['perks'].append(t)
                    elif t in RARITY:
                        row['rarity'] = row['rarity'] or t
                    elif t in SKILLS:
                        row['skill'] = row['skill'] or t
                    elif '×' in t:
                        row['mats'].append((ty, t))
                    elif role == 'name':
                        row['name'].append((ty, t))
                    elif role == 'mats':
                        row['mats'].append((ty, t))
                    elif role == 'rarity':
                        row['rarity'] = row['rarity'] or t
                    elif role == 'skill':
                        row['skill'] = row['skill'] or t
                    else:
                        row['perks'].append(t)
            rows.append(row)

        events.sort(key=lambda e: -e[1])
        for row in sorted(rows, key=lambda r: -r['y']):
            while events and events[0][1] > row['y']:
                _, _, txt, kind = events.pop(0)
                if kind == 'section':
                    section, subgroup = txt, None
                else:
                    subgroup = txt
            name = re.sub(r'\s+', ' ', ' '.join(t for _, t in sorted(row['name'],
                                                                    key=lambda p: -p[0]))).strip()
            if not name or not re.search(r'[А-Яа-яЁё]', name):
                continue
            # в книге у отдельных ячеек число сложности приклеено к названию
            m = re.match(r'^(.*?)\s+(\d)$', name)
            if m and row['complexity'] is None:
                name, row['complexity'] = m.group(1), int(m.group(2))
            mat_lines = []
            for _, t in sorted(row['mats'], key=lambda p: -p[0]):
                mat_lines.extend(t.split('\n'))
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
        print(f'  {sec}: {sum(cnt.values())}')
        for sub, n in cnt.most_common():
            print(f'      {sub}: {n}')
    print('без материалов:', sum(1 for r in recipes if not r['materials']))
    print('без сложности:', sum(1 for r in recipes if not r['complexity']))
    print('без редкости:', sum(1 for r in recipes if not r['rarity']))


if __name__ == '__main__':
    main()
