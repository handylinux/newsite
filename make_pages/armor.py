# -*- coding: utf-8 -*-
"""
armor.py — страницы ОБЫЧНОЙ брони (кожаная, боевая, металлическая,
синтетическая, рейдерская, охраны Убежища).

Данные: companion equipment/armor.json + i18n ru-RU. Части «Стандартного
комплекта» — из tiers.standard (6 строк: ФИЗ/ЭНРГ/РАД СУ, ВЕС, ЦЕНА,
РЕДКОСТЬ — у обычной брони колонки ПРОЧНОСТИ нет). Уровни (Укреплённая/
Тяжёлая) — вариантные таблицы из tiers (на мобильном НЕ транспонируются).
Если есть overrides/<set>.json (данные из утверждённых превью — русские
мод-таблицы со старого сайта), секции модов берутся оттуда.
Единые имена частей ВЕЗДЕ: ШЛЕМ/ТЕЛО/РУКИ/НОГИ.
"""
from .html import (esc, td, th_cell, render_card, render_variant,
                   render_tabs, render_accsection, build_article, PART_EMPTY)
from .data import AREA_TITLES, AREA_ORDER, image_src, slugify

STAT_ROWS = [('physicalDamageRating', 'ФИЗ. СУ'), ('energyDamageRating', 'ЭНРГ. СУ'),
             ('radiationDamageRating', 'РАД. СУ'),
             ('weight', 'ВЕС'), ('cost', 'ЦЕНА'), ('rarity', 'РЕДКОСТЬ')]
VAR_COLS = [('physicalDamageRating', 'ФИЗ. СУ'), ('energyDamageRating', 'ЭНРГ. СУ'),
            ('radiationDamageRating', 'РАД. СУ'), ('weight', 'ВЕС'),
            ('cost', 'ЦЕНА'), ('rarity', 'РЕДКОСТЬ')]
TIER_TITLES = {'standard': 'Стандартная', 'sturdy': 'Укреплённая', 'heavy': 'Тяжёлая'}


def piece_cards(pieces):
    out = {}
    for p in pieces:
        area = p['protectedAreas'][0]
        out[AREA_TITLES[area]] = [
            (lbl, '-' if (f == 'radiationDamageRating' and not p.get(f))
             else str(p.get(f, 0))) for f, lbl in STAT_ROWS]
    return out


def _variant_rows(tier_pieces):
    """Вариантная таблица: колонки ЧАСТЬ + 6 статов, строки — части."""
    header = [th_cell('ЧАСТЬ')] + [th_cell(lbl) for _, lbl in VAR_COLS]
    rows = [header]
    for p in tier_pieces:
        area = AREA_TITLES[p['protectedAreas'][0]]
        rows.append([th_cell(area)] + [td(str(p.get(f, 0))) for f, _ in VAR_COLS])
    return rows


def override_mods(ov):
    mods = []
    if ov.get('mod_sections'):                 # [(заголовок, секция-данные)]
        for title, sec in ov['mod_sections']:
            if sec.get('tabs'):
                tabs = [[{'title': s['title'], 'heads': s['heads'],
                          'rows': [[_c(c) for c in r] for r in s['rows']]}
                         for s in pane] for pane in sec['tabs']]
                mods.append((title, render_tabs(sec['tab_titles'], tabs,
                                                sec.get('prefix', ''))))
            else:
                spo = [{'title': s['title'], 'heads': s['heads'],
                        'rows': [[_c(c) for c in r] for r in s['rows']]}
                       for s in sec['spoilers']]
                mods.append((title, render_accsection(spo)))
    return mods


def _c(c):
    """Ячейка override-таблицы -> td/th с colspan."""
    if c.get('tag') == 'th':
        return th_cell(c['text'], c.get('colspan', 1))
    return td(c['text'], c.get('colspan', 1))


def build_page(D, maps, cfg, set_key, ov):
    piece, power, sets = maps
    title = sets.get(set_key, set_key)
    data = D['armor'][set_key]
    pieces = data['tiers']['standard']['pieces']

    cards = piece_cards(pieces)
    # сетка 2x2: у 3-частей слева сверху пустая ячейка, НАГРУДНИК справа
    if len(cards) == 4:
        parts_html = ''.join(render_card(n, cards[n])
                             for n in ('ШЛЕМ', 'ТЕЛО', 'РУКИ', 'НОГИ'))
    else:
        order = [n for n in ('ТЕЛО', 'РУКИ', 'НОГИ', 'ШЛЕМ') if n in cards]
        parts_html = PART_EMPTY + ''.join(render_card(n, cards[n]) for n in order)

    # overrides (данные утверждённых превью) приоритетнее companion
    if ov and ov.get('cards'):
        cards = ov['cards']
        order = [n for n in ('ТЕЛО', 'РУКИ', 'НОГИ', 'ШЛЕМ') if n in cards]
        parts_html = (PART_EMPTY if len(cards) != 4 else '') + \
            ''.join(render_card(n, cards[n]) for n in order)

    variants = []
    if ov and ov.get('variants'):
        for name, rws in ov['variants'].items():
            rows = [[_c(c) for c in r] for r in rws]
            variants.append(render_variant(name, rows))
    else:
        tiers = [t for t in data['tiers'].keys() if t != 'standard']
        for t in tiers[:2]:
            rws = _variant_rows(data['tiers'][t]['pieces'])
            variants.append(render_variant(TIER_TITLES.get(t, t), rws))

    descr = ov.get('descr') if ov else None
    mods = override_mods(ov) if ov else []

    img = image_src(cfg, slugify(title))
    return build_article(title, img, parts_html, descr=descr,
                         notes=(ov or {}).get('notes'),
                         variants=variants or None, mods=mods), title
