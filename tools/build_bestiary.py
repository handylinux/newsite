#!/usr/bin/env python3
"""
build_bestiary.py — раздел «Бестиарий» из старого сайта (SPPB) в разметку каталога.

Источник — старые SPPB-страницы существ (datacache/sppb_all.jsonl.gz, view_id = id старой
статьи). Новые статьи с тем же алиасом уже есть в категориях 10/11/12 — в них пишется
собранный текст (introtext), fulltext очищается.

Структура старой страницы существа (блоки идут в таком порядке):
  H  «Назад в категорию: …»     — выбрасываем
  H  название                    — становится заголовком страницы (h2#own-title)
  T  подзаголовок «Уровень 7, Мутировавшее Ракообразное, Обычное существо (45 XP)»
  I  картинка                    — hero-img
  T  таблица(ы) характеристик    — первая идёт рядом с картинкой, остальные во всю ширину
  H  ОСОБЕННОСТИ                 — список фич, {токены} → чипы
  H  ИНВЕНТАРЬ                   — обыск / потрошение
  T  описание                    — .descr
  T  у рейдеров ещё таблицы СИЛ/ВОС/… и НАВЫКИ

Правила оформления: в статье только разметка (классы .catalog/.amod/.chip…), стили — в
custom.css. Из старого HTML выбрасываются все style=..., font, span[style]; {/CD}
разворачивается в иконку Боевого Кубика; ссылки вида
index.php?option=com_content&view=article&id=333:mirelurk-meat&catid=28… переписываются
на новые SEF-адреса по datacache/sef-map.json (по алиасу, ид статьи на старом сайте
не совпадает с новым).

Запуск:
  python3 tools/build_bestiary.py --dry                  # разбор + отчёт, без записи
  python3 tools/build_bestiary.py                        # собрать out/bestiary/*.html
  python3 tools/build_bestiary.py --push                 # и опубликовать на сайт
  python3 tools/build_bestiary.py --only bolotnik --push
"""
import argparse
import gzip
import html
import json
import re
import os
import sys
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
DUMP = ROOT / 'datacache' / 'sppb_all.jsonl.gz'
SEF = ROOT / 'datacache' / 'sef-map.json'
OLDCATS = ROOT / 'datacache' / 'old-cats.json'
OLDMENU = ROOT / 'datacache' / 'old-menu.json'
MAP = ROOT / 'datacache' / 'bestiary-map.json'
OUT = ROOT / 'out' / 'bestiary'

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
CD_IMG = '<img class="cd-die" src="/images/CD.png" alt="Боевой Кубик">'

# ------------------------------------------------------------------ источники ---

def load_rows(view_ids):
    """view_id → самая длинная запись SPPB (у страниц бывают дубли-аддоны)."""
    want = set(view_ids)
    best = {}
    with gzip.open(DUMP, 'rt', encoding='utf-8') as f:
        for line in f:
            d = json.loads(line)
            vid = d.get('view_id')
            if vid not in want:
                continue
            if vid not in best or d.get('len', 0) > best[vid].get('len', 0):
                best[vid] = d
    out = {}
    for vid, d in best.items():
        raw = d['content']
        try:
            out[vid] = json.loads(raw[raw.find('['):])
        except Exception as e:                                  # noqa: BLE001
            print('  ! SPPB %s не разобрался: %s' % (vid, e), file=sys.stderr)
    return out


def blocks(tree):
    """Плоский список блоков в порядке вывода: (kind, payload)."""
    out = []

    def walk(node):
        if isinstance(node, dict):
            name = node.get('name')
            st = node.get('settings') if isinstance(node.get('settings'), dict) else {}
            if name == 'el-heading':
                out.append(('h', (st.get('text') or st.get('title') or '').strip()))
            elif name == 'el-text':
                t = st.get('text') or ''
                if t.strip():
                    out.append(('t', t))
            elif name == 'el-image':
                src = (st.get('image') or {}).get('src') or ''
                if src:
                    out.append(('i', src))
            for k, v in node.items():
                if k != 'settings':
                    walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(tree)

    # дедупликация повторов (в JSON бывают копии аддонов)
    seen, uniq = set(), []
    for kind, val in out:
        key = (kind, re.sub(r'\s+', ' ', val).strip())
        if key in seen:
            continue
        seen.add(key)
        uniq.append((kind, val))
    return uniq


# --------------------------------------------------------------- переписывание ---

class Linker:
    def __init__(self):
        sef = json.loads(SEF.read_text(encoding='utf-8'))
        self.by_alias = sef['by_alias']
        self.by_id = {int(k): v for k, v in sef['by_id'].items()}
        self.cat_paths = {'/' + p.lstrip('/') for p in self.by_alias.values()}
        self.cat_paths = {'/' + '/'.join(p.strip('/').split('/')[:-1]) for p in self.by_alias.values()}
        self.old_cats = json.loads(OLDCATS.read_text(encoding='utf-8'))
        self.old_menu = {int(k): v for k, v in json.loads(OLDMENU.read_text(encoding='utf-8')).items()}
        self.missed = []

    def fix(self, href, depth=0):
        """Старая ссылка → новый SEF-адрес (или None, если цель не найдена)."""
        h = html.unescape(href or '')
        if not h or h.startswith(('http://', 'https://', 'mailto:', '#')):
            return href
        # index.php?Itemid=430 — ссылка на пункт меню старого сайта: разворачиваем
        if 'option=' not in h and 'Itemid=' in h and depth < 3:
            m = re.search(r'Itemid=(\d+)', h)
            node = self.old_menu.get(int(m.group(1))) if m else None
            if node and node.get('link'):
                return self.fix(node['link'], depth + 1)
            self.missed.append(h)
            return None
        if 'option=com_content' not in h:
            return href
        m = re.search(r'view=article.*?[?&]id=(\d+)(?::([a-z0-9\-_]+))?', h)
        if m:
            alias = m.group(2)
            if alias and alias in self.by_alias:
                return self.by_alias[alias]
            nid = int(m.group(1))
            if not alias and nid in self.by_id:
                return self.by_id[nid]
            self.missed.append(h)
            return None
        m = re.search(r'view=categor(?:y|ies).*?[?&]id=(\d+)', h)
        if m:
            cid = m.group(1)
            info = self.old_cats.get(cid)
            if info:
                path = '/' + info['path'].strip('/')
                if path in self.cat_paths:
                    return path
            self.missed.append(h)
            return None
        return href


LINKER = None


def linker():
    global LINKER
    if LINKER is None:
        LINKER = Linker()
    return LINKER


# ----------------------------------------------------------------- санитайзер ---

DROP_ATTRS = re.compile(r'\s(?:style|class|data-mce-[a-z\-]+|border|cellpadding|cellspacing|width|height|align|valign|bgcolor|color|face|size)="[^"]*"', re.I)


def clean_fragment(frag):
    """Выбросить inline-стили и мусорные атрибуты, переписать ссылки, развернуть {/CD}."""
    frag = frag or ''
    frag = re.sub(r'</?mce:[^>]*>', '', frag, flags=re.I)
    frag = re.sub(r'<(span|font)[^>]*>', '', frag, flags=re.I)
    frag = re.sub(r'</(span|font)>', '', frag, flags=re.I)
    frag = DROP_ATTRS.sub('', frag)
    frag = re.sub(r'<p[^>]*>\s*(?:&nbsp;|<br\s*/?>|\s)*</p>', '', frag, flags=re.I)
    frag = frag.replace('{/CD}', CD_IMG)

    soup = BeautifulSoup(frag, 'html.parser')
    for a in soup.find_all('a'):
        new = linker().fix(a.get('href') or '')
        if new is None:
            a.unwrap()                                # цель не найдена — оставляем текст
        else:
            a['href'] = new
            for attr in list(a.attrs):
                if attr != 'href':
                    del a[attr]
    for img in soup.find_all('img'):            # DROP_ATTRS снял class — возвращаем иконке кубика
        if (img.get('src') or '').endswith('CD.png'):
            img['class'] = ['cd-die']
    out = str(soup)
    out = re.sub(r'\s+', ' ', out).strip()
    return out


def inner(frag, tag='p'):
    """Снять лишнюю обёртку <p>/<li>, если фрагмент — ровно один такой тег."""
    soup = BeautifulSoup((frag or '').strip(), 'html.parser')
    kids = [k for k in soup.children if getattr(k, 'name', None) or str(k).strip()]
    if len(kids) == 1 and getattr(kids[0], 'name', None) == tag:
        return kids[0].decode_contents().strip()
    return (frag or '').strip()


def chipify(text):
    """{Иммунитет к радиации} → <span class="chip">Иммунитет к радиации</span>."""
    def repl(m):
        return '<span class="chip">%s</span>' % m.group(1).strip()
    return re.sub(r'\{([^{}]{2,80})\}', repl, text)


def text_of(frag):
    return re.sub(r'\s+', ' ', BeautifulSoup(frag, 'html.parser').get_text(' ')).strip()


KEEP_ATTRS = {'colspan', 'rowspan', 'scope'}


def sanitize_table(tbl):
    """Старая HTML-таблица → .amod bt-able без inline-оформления.

    Структуру (colspan/rowspan, шапку, вложенные списки) сохраняем как есть:
    таблицы характеристик существ свёрстаны «блоками», пересборка по колонкам их ломает.
    Снимаем style/class/width/border/font и переписываем ссылки внутри ячеек.
    """
    soup = BeautifulSoup(str(tbl), 'html.parser')
    table = soup.find('table')
    if not table:
        return ''
    for tag in [table] + table.find_all(True):
        keep = {k: v for k, v in tag.attrs.items() if k in KEEP_ATTRS}
        tag.attrs = keep
    for tag in table.find_all(['span', 'font']):          # пустые обёртки JCE
        tag.unwrap()
    table['class'] = ['amod', 'bt-able']
    for a in table.find_all('a'):
        new = linker().fix(a.get('href') or '')
        if new is None:
            a.unwrap()
        else:
            a['href'] = new
    frag = str(table)
    frag = frag.replace('{/CD}', CD_IMG)
    frag = re.sub(r'<p[^>]*>\s*</p>', '', frag)
    return '<div class="tbl-scroll">%s</div>' % frag


def table_html(tbl):
    return sanitize_table(tbl)


def tables_in(frag):
    soup = BeautifulSoup(frag, 'html.parser')
    return [sanitize_table(t) for t in soup.find_all('table')]


def is_table_block(frag):
    return '<table' in frag.lower()


# -------------------------------------------------------------------- сборка ---

SECTION_HEADS = ('ОСОБЕННОСТИ', 'ИНВЕНТАРЬ', 'ИНВЕНТАРЬ:')


def parse(view_id):
    """Разложить страницу существа на смысловые части."""
    data = {'title': '', 'sub': '', 'image': '', 'first_table': '', 'blocks': [],
            'feats': [], 'inv': [], 'descr': [], 'extra': []}
    bl = blocks(load_rows([view_id])[view_id])

    mode = None
    for kind, val in bl:
        if kind == 'h':
            h = clean_fragment(val)
            if 'Назад в категорию' in h:
                continue
            if not data['title']:
                data['title'] = h
                continue
            up = text_of(h).upper()
            if up.startswith('ОСОБЕННОСТИ'):
                mode = 'feats'
                continue
            if up.startswith('ИНВЕНТАРЬ'):
                mode = 'inv'
                continue
            mode = None
            data['extra'].append('<h3 class="beast-h">%s</h3>' % h)
            continue

        if kind == 'i':
            if not data['image']:
                data['image'] = val
            continue

        # kind == 't'
        if is_table_block(val):
            for t in tables_in(val):
                if not t:
                    continue
                if mode in ('feats', 'inv'):
                    (data['feats'] if mode == 'feats' else data['inv']).append(t)
                elif not data['first_table'] and not data['sub']:
                    data['first_table'] = t
                elif not data['first_table'] and len(data['descr']) == 0 and len(data['extra']) == 0:
                    data['first_table'] = t
                else:
                    data['blocks'].append(t)
            continue

        frag = clean_fragment(val)
        txt = text_of(frag)
        if not txt:
            continue

        # длинный текст без списка после заголовка раздела — это уже описание
        long_plain = len(txt) > 220 and '<li' not in frag.lower()
        if mode == 'feats' and not long_plain:
            data['feats'].append(frag)
            continue
        if mode == 'inv' and not long_plain:
            data['inv'].append(frag)
            continue
        if long_plain:
            mode = None

        if not data['sub'] and len(txt) < 220:
            data['sub'] = chipify(inner(frag, 'p'))
            continue
        if len(txt) > 220:
            data['descr'].append(chipify(inner(frag, 'p')))
        else:
            data['blocks'].append(chipify(inner(frag, 'p')))
    return data


def feats_html(items):
    if not items:
        return ''
    lis = []
    for it in items:
        if it.startswith('<div class="tbl-scroll">'):
            lis.append('<li>%s</li>' % it)
            continue
        soup = BeautifulSoup(it, 'html.parser')
        for li in soup.find_all('li'):
            frag = chipify(inner(clean_fragment(str(li)), 'p'))
            if text_of(frag):
                lis.append('<li>%s</li>' % frag)
        if not soup.find_all('li'):
            for p in soup.find_all('p'):
                frag = chipify(inner(clean_fragment(str(p)), 'p'))
                if text_of(frag):
                    lis.append('<li>%s</li>' % frag)
    return '<ul class="beast-feats">%s</ul>' % ''.join(lis) if lis else ''


def inv_html(items):
    if not items:
        return ''
    lis = []
    for it in items:
        if it.startswith('<div class="tbl-scroll">'):
            lis.append('<li>%s</li>' % it)
            continue
        soup = BeautifulSoup(it, 'html.parser')
        for li in soup.find_all('li'):
            frag = inner(inner(clean_fragment(str(li)), 'p'), 'li')
            if text_of(frag):
                lis.append('<li>%s</li>' % frag)
        if not soup.find_all('li'):
            frag = inner(clean_fragment(it), 'p')
            if text_of(frag):
                lis.append('<li>%s</li>' % frag)
    return '<ul class="beast-inv">%s</ul>' % ''.join(lis) if lis else ''


def build(item, d):
    title = d['title'] or item['title']
    img = d['image']
    img = ('/' + img.lstrip('/')) if img else ''

    out = ['<div class="catalog"><div class="container">']
    out.append('<div class="row"><div class="col-12"><h2 id="own-title" class="page-title">%s</h2></div></div>' % title)
    if d['sub']:
        out.append('<p class="beast-sub">%s</p>' % d['sub'])
    out.append('<div class="row">')
    if img:
        out.append('<div class="col-12 col-lg-5 hero-img"><img alt="%s" src="%s"></div>'
                   % (html.escape(title, quote=True), html.escape(img, quote=True)))
    right = []
    if d['first_table']:
        right.append(d['first_table'])
    right += d['blocks'][:1] if d['blocks'] and not d['first_table'] else []
    out.append('<div class="col-12 col-lg-7 beast-stats">%s</div>' % ''.join(right))
    out.append('</div>')

    rest = d['blocks'][1:] if (d['blocks'] and not d['first_table']) else d['blocks']
    if rest or d['feats'] or d['inv'] or d['descr'] or d['extra']:
        out.append('<div class="row"><div class="col-12">')
        for b in rest:
            out.append('<div class="beast-block">%s</div>' % b)
        if d['feats']:
            out.append('<h3 class="beast-h">ОСОБЕННОСТИ</h3>')
            out.append(feats_html(d['feats']))
        if d['inv']:
            out.append('<h3 class="beast-h">ИНВЕНТАРЬ</h3>')
            out.append(inv_html(d['inv']))
        for p in d['descr']:
            out.append('<p class="descr">%s</p>' % p)
        for x in d['extra']:
            out.append(x)
        out.append('</div></div>')
    out.append('</div></div>')
    return '\n'.join(out)


# ----------------------------------------------------------------------- main ---

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--push', action='store_true')
    ap.add_argument('--only', nargs='*')
    args = ap.parse_args()

    items = json.loads(MAP.read_text(encoding='utf-8'))['items']
    if args.only:
        items = [i for i in items if i['alias'] in set(args.only)]

    OUT.mkdir(parents=True, exist_ok=True)
    pages, no_table, no_descr, no_img = [], [], [], []
    for item in items:
        d = parse(item['old_id'])
        if not d['first_table']:
            no_table.append(item['alias'])
        if not d['descr']:
            no_descr.append(item['alias'])
        if not d['image']:
            no_img.append(item['alias'])
        page = build(item, d)
        (OUT / (item['alias'] + '.html')).write_text(page, encoding='utf-8')
        pages.append((item, page))

    print('собрано: %d | без таблицы характеристик: %d | без описания: %d | без картинки: %d'
          % (len(pages), len(no_table), len(no_descr), len(no_img)))
    for name, lst in (('без таблицы', no_table), ('без описания', no_descr), ('без картинки', no_img)):
        if lst:
            print('  %s: %s' % (name, ', '.join(lst)))

    if LINKER and LINKER.missed:
        print('  ссылок без новой цели: %d' % len(LINKER.missed))
        for m in LINKER.missed[:8]:
            print('    ', m[:110])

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
            fail.append((item['alias'], str(e)[:160]))
    print('опубликовано: %d | ошибок: %d' % (ok, len(fail)))
    for f in fail[:10]:
        print('  !', f)


if __name__ == '__main__':
    main()
