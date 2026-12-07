# -*- coding: utf-8 -*-
"""
power_armor.py — страницы СИЛОВОЙ брони (X-01 и семейства T-серии/рейдеры).

Данные: companion equipment/powerArmor.json + i18n ru-RU (части, каркас) +
overrides/<set>.json (описание, плашки, моды — русские тексты из книги и
старого сайта). Структура секций модов — как в книге, утверждено:
  «Модификации системы»    — табы ШЛЕМ/ТЕЛО/РУКИ/НОГИ (учёт по конечностям);
  «Модификации обшивки»    — без табов (все «Любая»);
  «Модификации брони (Mk)» — табы ШЛЕМ/ТЕЛО/РУКИ/НОГИ (Mk II–VI каждой части).
Карточки частей: 7 строк — ФИЗ. СУ / ЭНРГ. СУ / РАД. СУ / ПРОЧНОСТЬ /
ВЕС / ЦЕНА / РЕДКОСТЬ (поле hp = ПРОЧНОСТЬ; слово «здоровье» не используется).
"""
import re
from .html import (esc, td, render_card, render_tabs, render_accsection,
                   build_article, PART_EMPTY)
from .data import AREA_TITLES, AREA_ORDER, RU_AREA, term_fix, image_src, slugify

STAT_ROWS = [('physicalDamageRating', 'ФИЗ. СУ'), ('energyDamageRating', 'ЭНРГ. СУ'),
             ('radiationDamageRating', 'РАД. СУ'), ('hp', 'ПРОЧНОСТЬ'),
             ('weight', 'ВЕС'), ('cost', 'ЦЕНА'), ('rarity', 'РЕДКОСТЬ')]

SYS_HEADS = ['МОДИФИКАЦИЯ', 'ЭФФЕКТ', 'ЧАСТЬ БРОНИ', 'ВЕС', 'ЦЕНА', 'Перки', 'Навык']

def frame_info(pa):
    """Каркас из companion: (СИЛА, вес, цена, редкость)."""
    p = pa['frame']['pieces'][0]
    s = p['modifiers']['attributeModifier']['STR']['value']
    return s, p['weight'], p['cost'], p['rarity']

def _fmt(v):
    return str(v)

def piece_cards(pieces):
    by_area = {p['protectedAreas'][0]: p for p in pieces}
    out = {}
    for area in AREA_ORDER:
        p = by_area[area]
        out[AREA_TITLES[area]] = [
            (lbl, '-' if p.get(f) is None else _fmt(p.get(f))) for f, lbl in STAT_ROWS]
    return out

def _row(heads, values):
    assert len(values) == len(heads), (len(values), len(heads))
    return [td(v) for v in values]

def _spo(title, heads, values, term_fix_effect=False):
    vals = list(values)
    if term_fix_effect:
        vals[1] = term_fix(vals[1])
    return {'title': title, 'heads': heads, 'rows': [_row(heads, vals)]}

def system_mods(ov):
    """Секция «Модификации системы» из overrides: файл pa_system_mods_ru.json
    (21 мод, 14 ячеек: шапка + данные) либо список в самом overrides."""
    import json, os
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    mods = []
    if 'system' in ov:
        mods = ov['system']
    else:
        fname = ov.get('system_mods_file', 'pa_system_mods_ru.json')
        data = json.load(open(os.path.join(here, 'overrides', fname), encoding='utf-8'))
        for m in data:
            c = m['cells']
            assert c[:7] == SYS_HEADS
            row = c[7:14]
            mods.append({'name': row[0], 'effect': row[1], 'part': row[2],
                         'weight': row[3], 'cost': row[4], 'perks': row[5],
                         'skill': row[6]})
    by_area = {'Head': [], 'Body': [], 'Hand': [], 'Leg': []}
    for m in mods:
        area = RU_AREA[m['part'].strip().lower()]
        by_area[area].append(_spo(m['name'], SYS_HEADS,
                                  (m['name'], m['effect'], m['part'], m['weight'],
                                   m['cost'], m['perks'], m['skill']),
                                  term_fix_effect=True))
    titles = [AREA_TITLES[a] for a in AREA_ORDER]
    tabs = [[s for s in by_area[a]] for a in AREA_ORDER]
    return render_tabs(titles, tabs, 'sys')

def coat_mods(ov):
    """«Модификации обшивки»: все «Любая» — без табов, аккордеоны."""
    coats = ov['coats']
    spo = [_spo(c['name'], SYS_HEADS,
                (c['name'], c['effect'], c['part'], c['weight'], c['cost'],
                 c['perks'], c['skill']), term_fix_effect=True)
           for c in coats]
    return render_accsection(spo)

def mk_mods(ov):
    """«Модификации брони (Mk)»: табы ШЛЕМ/ТЕЛО/РУКИ/НОГИ, в каждом Mk II–VI."""
    heads = ov['mk_heads']          # ['УЛУЧШЕНИЕ','ФИЗ. СУ','ЭНРГ. СУ','РАД. СУ',
    #                                 'ПРОЧНОСТЬ','ЧАСТЬ','ВЕС','ЦЕНА','ПЕРКИ']
    part_i = heads.index('ЧАСТЬ')
    by_part = {}
    for r in ov['mk']:
        spo = _spo(r[0], heads, r)
        by_part.setdefault(r[part_i], []).append(spo)
    titles, tabs = [], []
    for area in ('Шлем', 'Тело', 'Рука', 'Нога'):
        titles.append(AREA_TITLES[{'Шлем': 'Head', 'Тело': 'Body',
                                   'Рука': 'Hand', 'Нога': 'Leg'}[area]])
        tabs.append(by_part.get(area, []))
    assert all(tabs), 'в overrides Mk нет части: %s' % [len(t) for t in tabs]
    return render_tabs(titles, tabs, 'mk')

def build_page(D, maps, cfg, set_key, ov):
    piece, power, sets = maps
    title, names = power[set_key]
    data = D['power'][set_key]
    pieces = data['pieces']

    cards = piece_cards(pieces)
    parts_html = PART_EMPTY + ''.join(render_card(n, cards[n])
                                      for n in ('ТЕЛО', 'РУКИ', 'НОГИ'))
    if len(cards) == 4:                        # полный комплект 2x2
        parts_html = ''.join(render_card(n, cards[n])
                             for n in ('ШЛЕМ', 'ТЕЛО', 'РУКИ', 'НОГИ'))

    fr = frame_info(D['power'])
    notes = []
    if ov:
        descr = ov.get('descr')
        for n in ov.get('notes', []):
            notes.append((n[0], n[1].replace('{FRAME_STR}', str(fr[0]))
                                .replace('{FRAME_W}', str(fr[1]))
                                .replace('{FRAME_COST}', str(fr[2]))
                                .replace('{FRAME_RARITY}', str(fr[3]))))
        mods = []
        if ov.get('system_mods_file') or ov.get('system'):
            mods.append(('Модификации системы', system_mods(ov)))
        if ov.get('coats'):
            mods.append(('Модификации обшивки', coat_mods(ov)))
        if ov.get('mk'):
            mods.append(('Модификации брони (Mk)', mk_mods(ov)))
    else:
        descr, mods = None, []

    img = image_src(cfg, slugify(title))
    return build_article(title, img, parts_html, descr=descr,
                         notes=notes or None, mods=mods or None), title
