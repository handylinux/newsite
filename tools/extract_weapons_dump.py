# -*- coding: utf-8 -*-
"""
extract_weapons_dump.py — разовое извлечение оружейных страниц из дампа
старого сайта (SPPB v5) в overrides/weapons-dump.json.

Запуск:
    python3 tools/extract_weapons_dump.py /путь/к/dump.sql
    (или env WEAPONS_DUMP; по умолчанию /tmp/newsite/c54016_fallout_2d20_ru.sql)

Что делает:
  - берёт статьи категорий оружия (старые id 16/18/20/21/25/26/27),
    для каждой — самую большую SPPB-страницу (view_id = id статьи);
  - из v5-контента вытаскивает: картинку (src), hero-таблицу характеристик,
    описание, плашку «рукоять/ложе» (если есть), табы слотов с аккордеонами
    и мод-таблицами (шапка = heading в sp_table_advanced_item, ячейки =
    text_block в content);
  - токенизирует HTML ячеек: <img Боевой Кубик> -> {/CD}, dotted-tooltip ->
    {Термин}; продублированные в ячейках тексты тултипов ВЫРЕЗАЕТ
    (словарь — datacache/rereplacer-70.sql, тот же, что на сайте);
  - складывает overrides/weapons-dump.json: [{title, alias, catid, image,
    hero, descr, note, tabs}] — источник данных для make_pages/weapons.py.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, '/home/user/migration')      # парсеры дампа из миграции
from build_convert_sql import parse_values, cols_of_stream, dec

DUMP = sys.argv[1] if len(sys.argv) > 1 else os.environ.get(
    'WEAPONS_DUMP', '/tmp/newsite/c54016_fallout_2d20_ru.sql')
OUT = os.path.join(HERE, 'overrides', 'weapons-dump.json')
RR70 = os.path.join(HERE, 'datacache', 'rereplacer-70.sql')

WEAPON_CATS = {16, 18, 20, 21, 25, 26, 27}      # старые id категорий оружия

# ---------------------------------------------------------------- тултипы ---
def load_tooltips():
    tips = {}
    s = open(RR70, encoding='utf-8').read()
    for m in re.finditer(r"VALUES \('([^']+)', '', '', '', '(.*?)', '(.*?)', 'body'", s, re.S):
        term = re.sub(r'[“”"]', '', m.group(2))
        txt = re.search(r'<span class="tooltip-text">(.*?)</span>', m.group(3), re.S)
        if txt and term not in tips:
            tips[term] = re.sub(r'\s+', ' ', txt.group(1)).strip()
    return tips

TOOLTIPS = load_tooltips()

def _unescape(x):
    return x.replace('&nbsp;', ' ')

def cell_tokens(html):
    """HTML ячейки -> чистый текст с токенами {/CD}/{Термин};
    продублированные тексты тултипов вырезаются; <br> -> перевод строки."""
    x = re.sub(r'<img[^>]*alt="Боевой Кубик"[^>]*>', '{/CD}', html)
    x = re.sub(r'<img[^>]*alt="Боевой кубик"[^>]*>', '{/CD}', x)
    x = re.sub(r'<span class="dotted-tooltip">(.*?)'
               r'<span class="tooltip-text">.*?</span>\s*</span>',
               lambda m: '{%s}' % re.sub(r'[“”"]', '', m.group(1)).strip(), x, flags=re.S)
    # термины в кавычках -> {Термин}
    for term in sorted(TOOLTIPS, key=len, reverse=True):
        for q in ('“%s”', '"%s"', '“%s“', '„%s“'):
            x = x.replace(q % term, '{%s}' % term)
    # вырезать продублированные тексты тултипов
    for term, tip in TOOLTIPS.items():
        pat = r'\s*'.join(re.escape(w) for w in tip.split())
        x = re.sub(r'[\s,;]*' + pat + r'[\s]*', ' ', x)
    x = re.sub(r'<br\s*/?>', '\n', x)
    x = re.sub(r'<[^>]+>', '', x)
    x = _unescape(x)
    x = re.sub(r'[ \t]+', ' ', x)
    x = re.sub(r'\s+,', ',', x)
    return '\n'.join(p.strip(' ,') for p in x.split('\n') if p.strip(' ,'))

def strip_text(html):
    x = re.sub(r'<br\s*/?>', '\n', html)
    x = re.sub(r'<[^>]+>', '', x)
    x = re.sub(r'[ \t]+', ' ', x)
    return _unescape(x).strip()

# ------------------------------------------------------------- парсинг v5 ---
def walk_addons(nodes, out):
    """Аддоны в порядке документа (включая содержимое табов/аккордеонов)."""
    for s in (nodes if isinstance(nodes, list) else [nodes]):
        if not isinstance(s, dict):
            continue
        for col in s.get('columns') or []:
            for a in col.get('addons') or []:
                st = a.get('settings') or {}
                out.append(a)
                for it in st.get('sp_tab_item', []) + st.get('sp_accordion_item', []):
                    walk_addons(it.get('content') or [], out)

def parse_table(a):
    st = a['settings']
    heads = []
    for hc in st.get('sp_table_advanced_item') or []:
        for nd in hc.get('content') or []:
            t = (nd.get('settings') or {}).get('title')
            if t:
                heads.append(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', t)).strip())
    rows = []
    for r in st.get('table_advanced_item') or []:
        cells = []
        for cc in r.get('table_advanced_item') or []:
            txt = ''
            for nd in cc.get('content') or []:
                t = (nd.get('settings') or {}).get('text')
                if t:
                    txt = t
                    break
            cells.append(cell_tokens(txt))
        rows.append(cells)
    return heads, rows

def collect_byid(nodes, byid):
    """Все узлы с id (секции, ряды, аддоны) — для nested_row-ссылок."""
    if isinstance(nodes, list):
        for n in nodes:
            collect_byid(n, byid)
    elif isinstance(nodes, dict):
        if nodes.get('id'):
            old = byid.get(nodes['id'])
            # при дубликатах id предпочитаем полноценную секцию (с columns)
            if old is None or (nodes.get('columns') and not old.get('columns')):
                byid[nodes['id']] = nodes
        for k in ('columns', 'addons', 'content', 'children'):
            if nodes.get(k):
                collect_byid(nodes[k], byid)
        st = nodes.get('settings')
        if isinstance(st, dict):
            for k in ('sp_tab_item', 'sp_accordion_item',
                      'sp_table_advanced_item', 'table_advanced_item'):
                if st.get(k):
                    collect_byid(st[k], byid)
            if st.get('content'):
                collect_byid(st['content'], byid)

def parse_page(content):
    c = json.loads(content)
    # nested_row-ссылки: реальные секции могут лежать в любом узле дерева
    byid = {}
    collect_byid(c, byid)
    items = []
    walk_addons(c, items)
    rec = {'image': None, 'hero': [], 'descr': None, 'note': None, 'tabs': []}
    tbs = []
    for a in items:
        name = a.get('name')
        st = a.get('settings') or {}
        if name == 'image' and rec['image'] is None:
            rec['image'] = (st.get('image') or {}).get('src')
        elif name == 'text_block':
            tbs.append(st.get('text') or '')
        elif name == 'tab':
            for it in st.get('sp_tab_item') or []:
                pane = {'title': re.sub(r'\s+', ' ', it.get('title') or '').strip().upper(),
                        'spoilers': []}
                # панель -> ссылка на секцию с аккордеоном (nested_row)
                ref = (it.get('content') or [{}])[0]
                sec = byid.get(ref.get('id'))
                inner = []
                if sec is not None:
                    walk_addons([sec], inner)
                else:                    # фолбэк: аккордеон прямо в панели
                    walk_addons(it.get('content') or [], inner)
                for ia in inner:
                    ist = ia.get('settings') or {}
                    if ia.get('name') != 'accordion':
                        continue
                    for acc in ist.get('sp_accordion_item') or []:
                        # элемент аккордеона -> ссылка на секцию с таблицей
                        ref2 = (acc.get('content') or [{}])[0]
                        tsec = byid.get(ref2.get('id'))
                        deeper = []
                        if tsec is not None:
                            walk_addons([tsec], deeper)
                        else:
                            walk_addons(acc.get('content') or [], deeper)
                        heads, rows = None, []
                        for ta in deeper:
                            if ta.get('name') == 'table_advanced':
                                heads, rows = parse_table(ta)
                        if heads and rows:
                            pane['spoilers'].append({'title': acc.get('title') or '',
                                                     'heads': heads,
                                                     'rows': rows})
                rec['tabs'].append(pane)
    # hero / descr / note
    hero_html = next((t for t in tbs if '<table' in t), None)
    if hero_html:
        rows = re.findall(r'<tr[^>]*>(.*?)</tr>', hero_html, re.S)
        for r in rows:
            cs = re.findall(r'<t([hd])([^>]*)>(.*?)</t\1>', r, re.S)
            ths = [c for c in cs if c[0] == 'h']
            tds = [c for c in cs if c[0] == 'd']
            if len(ths) == 1 and tds:
                val = '<br>'.join(cell_tokens(t[2]) for t in tds)
                rec['hero'].append([strip_text(ths[0][2]), val])
        rest = tbs[tbs.index(hero_html) + 1:]
        texts = [strip_text(t) for t in rest]
        texts = [t for t in texts if t]
        if texts:
            rec['descr'] = texts[0]
            if len(texts) > 1 and ('рукоять' in texts[1].lower() or 'ложе' in texts[1].lower()):
                rec['note'] = texts[1]
    return rec

# ------------------------------------------------------------------- дамп ---
def main():
    cols = {}
    with open(DUMP, encoding='utf-8', errors='replace') as f:
        cols['jos_content'] = cols_of_stream(f, 'jos_content')
        cols['jos_sppagebuilder'] = cols_of_stream(f, 'jos_sppagebuilder')
    arts, pages = {}, {}
    with open(DUMP, encoding='utf-8', errors='replace') as f:
        for line in f:
            if line.startswith('INSERT INTO `jos_content` VALUES'):
                for v in parse_values(line.rstrip('\n')):
                    d = dict(zip(cols['jos_content'], [dec(x) if x is not None else '' for x in v]))
                    if int(d['catid']) in WEAPON_CATS:
                        arts[int(d['id'])] = {'title': d['title'].strip(),
                                              'alias': d['alias'], 'catid': int(d['catid'])}
            elif line.startswith('INSERT INTO `jos_sppagebuilder` VALUES'):
                for v in parse_values(line.rstrip('\n')):
                    d = dict(zip(cols['jos_sppagebuilder'], [dec(x) if x is not None else '' for x in v]))
                    if d['extension'] == 'com_content' and d['extension_view'] == 'article':
                        vid = int(d['view_id'])
                        if vid in arts and len(d['content']) > len(pages.get(vid, '')):
                            pages[vid] = d['content']
    out = []
    for aid in sorted(arts):
        rec = dict(arts[aid])
        rec['id'] = aid
        if aid in pages:
            rec.update(parse_page(pages[aid]))
        out.append(rec)
    # сводка
    n_hero = sum(1 for r in out if r.get('hero'))
    n_descr = sum(1 for r in out if r.get('descr'))
    n_note = sum(1 for r in out if r.get('note'))
    n_tabs = sum(len(r.get('tabs') or []) for r in out)
    n_spo = sum(len(p['spoilers']) for r in out for p in r.get('tabs') or [])
    n_img = sum(1 for r in out if r.get('image'))
    print('статей: %d | hero: %d | descr: %d | note: %d | табов: %d | спойлеров: %d | картинок: %d'
          % (len(out), n_hero, n_descr, n_note, n_tabs, n_spo, n_img))
    bad = [r['title'] for r in out if not r.get('hero') or not r.get('tabs')]
    if bad:
        print('БЕЗ hero/табов:', bad)
    json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('->', OUT)

if __name__ == '__main__':
    main()
