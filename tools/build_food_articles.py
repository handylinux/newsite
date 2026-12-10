#!/usr/bin/env python3
"""
build_food_articles.py — раздел «Еда» из старого сайта (SPPB) в разметку каталога.

Источник текста и таблиц — старый сайт (правило проекта: тексты берём там).
Карта «новый материал ↔ старая страница» лежит в datacache/food-map.json
(собрана по alias, 76 из 76 совпали).

Что вытаскиваем со старой страницы еды:
  заголовок, картинку, описание (текстовый аддон) и таблицу свойств
  с колонками НАЗВАНИЕ / ВОСПОЛНЯЕТ ЖИЗНЕЙ / ПРОЧИЕ ЭФФЕКТЫ / ОБЛУЧЕНА? / ВЕС / ЦЕНА / РЕДКОСТЬ.

Разметка — та же каталожная обвязка, что у брони и оружия (.catalog → .container,
page-title, hero-img, таблица .amod с data-th для мобильного транспонирования).
Ничего не сочиняем: если у старой страницы нет описания или таблицы — пишем
в отчёт, а не придумываем.

Запуск:
  python3 tools/build_food_articles.py --dry             # только проверка данных
  python3 tools/build_food_articles.py                   # собрать out/food/*.html
  python3 tools/build_food_articles.py --push            # и опубликовать на сайт
  python3 tools/build_food_articles.py --only zapechennyj-duten --push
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
MAP = ROOT / 'datacache' / 'food-map.json'
OUT = ROOT / 'out' / 'food'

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
# ------------------------------------------------------------------ разбор ---

def plain(x):
    t = re.sub(r'<[^>]+>', ' ', x or '')
    t = html.unescape(t).replace('\u00a0', ' ')      # &lt;1 → <1, &nbsp; → пробел
    return re.sub(r'\s+', ' ', t).strip()


def load_rows(view_ids):
    """JSON конструктора по view_id (один проход по дампу)."""
    need = set(view_ids)
    best = {}
    with gzip.open(DUMP, 'rt', encoding='utf-8') as f:
        for line in f:
            r = json.loads(line)
            if r['view_id'] in need and len(r['content'] or '') > len(best.get(r['view_id'], '')):
                best[r['view_id']] = r['content']
    out = {}
    for vid, raw in best.items():
        if raw.strip():
            out[vid] = json.loads(raw[raw.find('['):])
    return out


def extract(tree):
    """Заголовок, картинка, описание, таблица свойств."""
    data = {'title': '', 'image': '', 'descr': '', 'head': [], 'row': [], 'tables': 0}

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
            if name == 'table_advanced':
                data['tables'] += 1
                head = [plain((c.get('content') or [{}])[0].get('settings', {}).get('text', '')) or (c.get('title') or '')
                        for c in (st.get('sp_table_advanced_item') or [])]
                body = st.get('table_advanced_item') or []
                rows = [[plain((c.get('content') or [{}])[0].get('settings', {}).get('text', ''))
                         for c in (r.get('table_advanced_item') or [])] for r in body]
                if head and rows and not data['head']:
                    data['head'], data['row'] = head, rows[0]
            if isinstance(st.get('text'), str) and '<table' not in st['text']:
                t = plain(st['text'])
                if len(t) > 40 and 'Назад в категорию' not in t and not data['descr']:
                    data['descr'] = t
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(tree)
    return data


# ------------------------------------------------------- сверка с приложением ---
PWA_EN = ROOT / 'datacache' / 'consumables' / 'food.json'
PWA_RU = ROOT / 'datacache' / 'consumables-ru' / 'food.json'


def norm(s):
    return re.sub(r'[^а-яёa-z0-9]+', '', (s or '').lower().replace('ё', 'е'))


_pwa = None


def pwa_stats(name):
    """Вес/цена/редкость позиции из данных приложения (en-файл) по русскому названию."""
    global _pwa
    if _pwa is None:
        _pwa = {}
        try:
            en = json.loads(PWA_EN.read_text(encoding='utf-8'))
            ru = json.loads(PWA_RU.read_text(encoding='utf-8'))
            en = en if isinstance(en, list) else list(en.values())
            ru = ru if isinstance(ru, list) else list(ru.values())
            by_id = {x.get('id'): x for x in en}
            for x in ru:
                _pwa[norm(x.get('name'))] = by_id.get(x.get('id'), {})
        except Exception as e:                      # нет файлов — просто не сверяем
            print('  (данные приложения недоступны: %s)' % e, file=sys.stderr)
    return _pwa.get(norm(name))


def fmt_weight(w):
    if w is None:
        return None
    return '<1' if 0 < float(w) < 1 else ('%g' % float(w))


# ------------------------------------------------------------------ вёрстка ---

# {/CD} — токен старого сайта (ReReplacer → «Боевой Кубик»). На новом сайте правила нет,
# поэтому разворачиваем сами; размер иконки задаётся в custom.css (.cd-die).
CD_IMG = '<img class="cd-die" src="/images/CD.png" alt="Боевой Кубик">'


def esc(text):
    return html.escape(text or '').replace('{/CD}', CD_IMG)


def table_html(head, row):
    th = ''.join('<th>%s</th>' % esc(h) for h in head)
    td = ''.join('<td data-th="%s">%s</td>' % (esc(head[i]) if i < len(head) else '', esc(v))
                 for i, v in enumerate(row))
    return ('<div class="tbl-scroll"><table class="amod bt-able"><thead><tr>%s</tr></thead>'
            '<tbody><tr>%s</tr></tbody></table></div>' % (th, td))


def build(item, d):
    title = d['title'] or item['new_title']
    fixes = []
    head, row = d['head'], list(d['row'])
    # На старом сайте у двух позиций в таблицу попала строка соседнего блюда
    # (копипаст): имя и числовые поля приводим к самой позиции + данным приложения.
    if row and norm(row[0]) != norm(title):
        fixes.append('%s: «%s» → «%s»' % (item['alias'], row[0], title))
        row[0] = title
        p = pwa_stats(title)
        if p:
            if len(row) > 6:
                row[4] = fmt_weight(p.get('weight')) or row[4]
                row[5] = '%g' % p['cost'] if p.get('cost') is not None else row[5]
                row[6] = '%g' % p['rarity'] if p.get('rarity') is not None else row[6]
                fixes.append('   цифры по приложению: вес %s, цена %s, редкость %s'
                             % (row[4], row[5], row[6]))
    img = d['image']
    img = ('/' + img) if img and not img.startswith('/') else img

    out = ['<div class="catalog"><div class="container">']
    out.append('<div class="row"><div class="col-12"><h2 id="own-title" class="page-title">%s</h2></div></div>'
               % esc(title))
    out.append('<div class="row">')
    if img:
        out.append('<div class="col-12 col-lg-5 hero-img"><img alt="%s" src="%s"></div>'
                   % (esc(title), esc(img)))
    out.append('<div class="col-12 col-lg-7">')
    if d['descr']:
        out.append('<p class="descr">%s</p>' % esc(d['descr']))
    out.append('</div></div>')
    if head and row:            # таблица из 7 колонок не влезает в половину — на всю ширину
        out.append('<div class="row"><div class="col-12">')
        out.append(table_html(head, row))
        out.append('</div></div>')
    out.append('</div></div>')
    return '\n'.join(out), fixes


# --------------------------------------------------------------------- main ---

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--push', action='store_true')
    ap.add_argument('--only', nargs='*')
    args = ap.parse_args()

    items = json.loads(MAP.read_text(encoding='utf-8'))['items']
    if args.only:
        items = [i for i in items if i['alias'] in set(args.only)]
    rows = load_rows([i['old_id'] for i in items if i['old_id']])

    OUT.mkdir(parents=True, exist_ok=True)
    done, no_data, no_table, pages = [], [], [], []
    for item in items:
        tree = rows.get(item['old_id'])
        if not tree:
            no_data.append(item['alias'])
            continue
        d = extract(tree)
        if not (d['head'] and d['row']):
            no_table.append(item['alias'])
        if not d['descr']:
            no_data.append(item['alias'] + ' (без описания)')
        page, fixes = build(item, d)
        if fixes:
            print('  правка данных: ' + '; '.join(fixes))
        (OUT / (item['alias'] + '.html')).write_text(page, encoding='utf-8')
        pages.append((item, page))
        done.append(item['alias'])

    print('собрано: %d | без SPPB: %d | без таблицы свойств: %d' % (len(done), len(no_data), len(no_table)))
    if no_data:
        print('  без описания/данных:', ', '.join(no_data[:10]))
    if no_table:
        print('  без таблицы:', ', '.join(no_table[:10]))

    if args.dry or not args.push:
        return

    sys.path.insert(0, str(ROOT / 'make_pages'))
    from joomla_api import JoomlaAPI
    api = JoomlaAPI(SITE, TOKEN)
    ok, fail = 0, []
    for item, page in pages:
        try:
            api.update_article(item['new_id'], {'introtext': page, 'fulltext': ''})
            ok += 1
        except Exception as e:                                  # noqa: BLE001
            fail.append((item['alias'], str(e)[:120]))
    print('опубликовано: %d | ошибок: %d' % (ok, len(fail)))
    for f in fail[:10]:
        print('  !', f)
    if fail:
        (ROOT / 'out' / 'food-push-fails.json').write_text(
            json.dumps(fail, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
