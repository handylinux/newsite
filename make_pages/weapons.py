# -*- coding: utf-8 -*-
"""
weapons.py — страницы ОРУЖИЯ в утверждённой вёрстке (эталон «Гладкоствол v3»).

Данные: overrides/weapons-dump.json (RU-страницы старого сайта, извлечённые
tools/extract_weapons_dump.py: hero-таблица, описание, плашка, табы слотов
с мод-таблицами 1:1) + companion (сверка цифр: урон/скорость/вес/цена/редкость;
расхождения — в out/weapons-mismatch.json, не блокируют сборку).

Структура страницы (стандарт каталога):
  строка 1: 6+6 — заголовок оружия и картинка | таблица характеристик (10 пар);
  строка 2: описание;
  строка 3: плашка-пояснение (только если была на исходной странице);
  строка 4: «Поддерживаемые модификации» + табы слотов, в табах аккордеоны
            с мод-таблицами (макс 1 открыт).
Токены ReReplacer ({/CD}, {Термин}) остаются текстом 1:1 со старым сайтом.
«Назад в категорию» — от Joomla, в шаблон не входит.
"""
import json
import os
import re
import unicodedata

from .html import (esc, td, render_hstat, render_tabs, build_weapon_article)
from .data import image_src, slugify

CAT_ALIAS = {16: 'energooruzhie', 18: 'strelkovoe-oruzhie',
             20: 'oruzhie-blizhnego-boya', 21: 'tyazhjoloe-oruzhie',
             25: 'atleticheskoe-oruzhie', 26: 'vzryvchatka',
             27: 'metatelnoe-oruzhie'}

HERO_LABELS = ['ТИП ПАТРОНА', 'ТИП УРОНА', 'УРОН', 'ЭФФЕКТ', 'СКОРОСТЬ СТРЕЛЬБЫ',
               'ДИСТАНЦИЯ', 'КАЧЕСТВА', 'ВЕС', 'ЦЕНА', 'РЕДКОСТЬ']


def _norm(name):
    s = unicodedata.normalize('NFKC', name or '').lower().replace('ё', 'е')
    s = re.sub(r'[«»"“”\'\u00a0().]', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def companion_index(D):
    """норм. имя -> запись companion (без unarmed_human)."""
    out = {}
    for x in D['weapons']:
        if x['id'] == 'unarmed_human':
            continue
        for it in D['i18n_weapons']:
            if it.get('id') == x['id'] and it.get('name'):
                out.setdefault(_norm(it['name']), x)
                break
    return out


# названия старого сайта, отличающиеся от companion (нормализованные)
MANUAL_MATCH = {
    'пистолет-пулемёт томпсона томми-ган': 'пп томпсона',
    'револьвер магнум кал 357': 'револьвер магнум кал .357',
    'противопехотный 25-мм гранатомёт gra': 'противопехотный 25-мм гранатомёт',
    'самозарядная винтовка gra': 'самозарядная винтовка',
    'алюминиевая бейсбольная бита': 'алюминиевая бита',
    'атомайзер инопланетян': 'атомайзер пришельцев',
    'дезинтегратор чужого': 'дезинтегратор пришельцев',
    'бластер чужих': 'бластер пришельцев',
    'пулемёт калибра 50': 'пулемёт калибра .50',
    'сигнальный пистолет': None,            # в companion нет — без сверки
    'самодельное лассо': None,
    'пороховой карабин': None,
    'пистолет-инъектор': None,
    'криомина': None,
    'импульсная мина': None,
    'умная осколочная граната': None,
    'электросварка': None,
    'стен-инъектор': None,
    'сварочная горелка': None,
}


def _num(s):
    m = re.search(r'-?\d+(?:[.,]\d+)?', str(s).replace(',', '.'))
    return m.group(0) if m else None


def _f(x):
    try:
        return float(str(x).replace(',', '.'))
    except (TypeError, ValueError):
        return None


def verify(rec, w):
    """Сверка цифр страницы с companion -> список расхождений."""
    hero = {k: v for k, v in rec['hero']}
    pairs = [('УРОН', 'damage'), ('СКОРОСТЬ СТРЕЛЬБЫ', 'fireRate'),
             ('ВЕС', 'weight'), ('РЕДКОСТЬ', 'rarity')]
    diffs = []
    for lbl, f in pairs:
        a = _num(hero.get(lbl, ''))
        b = w.get(f)
        fa, fb = _f(a), _f(b)
        if a is None or b is None:
            continue
        if fa is None or fb is None:          # '<1' и прочее нечисловое
            if str(a).strip() != str(b).strip():
                diffs.append('%s: сайт %s / companion %s' % (lbl, a, b))
            continue
        if abs(fa - fb) > 1e-9:
            diffs.append('%s: сайт %s / companion %s' % (lbl, a, b))
    return diffs


def build_page(D, cfg, rec, matched=None):
    title = rec['title']
    hero = [(k, v) for k, v in rec['hero']]
    # у ближнего боя/взрывчатки своих строк меньше (нет патрона/скорости) —
    # состав 1:1 со старым сайтом; известные метки: 10 стандартных + «ТИП»
    known = set(HERO_LABELS) | {'ТИП'}
    for k, _ in hero:
        assert k in known, '%s: неизвестная строка %r' % (title, k)

    # картинка: прежний файл переезжает в images/weapons/<alias>.<ext>
    old_src = rec.get('image') or ''
    ext = os.path.splitext(old_src)[1].lower().lstrip('.') or 'png'
    if ext == 'jpeg':
        ext = 'jpg'
    alias = slugify(title)
    img = '/images/weapons/%s.%s' % (alias, ext)

    hstat_html = render_hstat(hero)

    mods = []
    if rec.get('tabs'):
        titles = [p['title'] for p in rec['tabs']]
        panes = []
        for p in rec['tabs']:
            spo = []
            for s in p['spoilers']:
                rows = [[td(v) for v in r] for r in s['rows']]
                spo.append({'title': s['title'], 'heads': s['heads'], 'rows': rows})
            panes.append(spo)
        mods.append(('Поддерживаемые модификации', render_tabs(titles, panes)))

    note = None
    if rec.get('note') and rec['note']:
        note = ('Пистолет или карабин?', rec['note'])

    html = build_weapon_article(title, img, hstat_html, rec.get('descr'),
                                [note] if note else None, mods)
    info = {'title': title, 'alias': alias, 'cat_alias': CAT_ALIAS[rec['catid']],
            'image_old': old_src, 'image_new': img, 'html': html}
    if matched:
        info['mismatch'] = verify(rec, matched)
    return html, info


def build_all(D, cfg):
    """[(html, info)] по всем оружейным страницам дампа (лендинги — мимо)."""
    dump = json.load(open(os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), 'overrides', 'weapons-dump.json'),
        encoding='utf-8'))
    idx = companion_index(D)
    out, unmatched, matched_n = [], [], 0
    for rec in dump:
        if not rec.get('hero'):          # лендинги категорий — не оружие
            continue
        w = idx.get(_norm(rec['title']))
        if w is None:
            w = idx.get(MANUAL_MATCH.get(_norm(rec['title']), ''))
        if w is None and _norm(rec['title']) in MANUAL_MATCH:
            unmatched.append(rec['title'])  # знаем, что пары нет — без сверки
            out.append(build_page(D, cfg, rec, None))
            continue
        if w is None:
            unmatched.append(rec['title'])
        else:
            matched_n += 1
        out.append(build_page(D, cfg, rec, w))
    return out, unmatched, matched_n


QUOTED_RE = re.compile(r'[«“„"]([A-ZА-ЯЁ][^«»“”„"]{2,})[»“”„"]')

def missing_terms(pages):
    """Термины в кавычках в ТАБЛИЦАХ/характеристиках, не ставшие токенами {…}
    (заголовки страниц/спойлеров исключены) — их нет в ReReplacer."""
    import re as _re
    token_re = _re.compile(r'\{([^{}]+)\}')
    strip_el = _re.compile(
        r'<h2 class="page-title">.*?</h2>|<h2 class="note-title">.*?</h2>|'
        r'<button class="asp-h">.*?</button>|<li data-tab="[^"]*">.*?</li>|'
        r'<h3 class="part-name">.*?</h3>|<h3 class="var-name">.*?</h3>|'
        r'<th[^>]*>.*?</th>', _re.S)
    titles = {_norm(i['title']) for h, i in pages}
    titles |= {'умная осколочная граната'}    # часть названия с «Умная»
    out = {}
    for html, info in pages:
        body = strip_el.sub(' ', html)
        toks = set(token_re.findall(body))
        # текст без тегов и атрибутов data-th (иначе они попадают в кавычки)
        plain = _re.sub(r'data-th="[^"]*"', ' ', body)
        plain = _re.sub(r'<[^>]+>', ' ', plain)
        plain = token_re.sub(' ', plain)
        for m in QUOTED_RE.finditer(plain):
            t = m.group(1).strip()
            if t and len(t) >= 3 and not _re.search(r'\d', t) \
               and _norm(t) not in titles \
               and t not in toks and t not in out:
                out[t] = info['title']
    return out
