# -*- coding: utf-8 -*-
"""bestiary_extract.py — разбор живых статей бестиария в JSON по модели карточки.

Вход:  datacache/bestiary-raw.json (выгрузка tools/_dump_bestiary.php)
Выход: data/bestiary/<alias>.json  — по файлу на существо (1 статья = 1 существо)

Разбор эвристический, спорные места складываются в поле "_issues" и печатаются
в конце — их надо смотреть глазами до заливки.

  python3 tools/bestiary_extract.py
"""
import json
import os
import re
import sys

from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'datacache/bestiary-raw.json')
OUTDIR = os.path.join(ROOT, 'data/bestiary')

CHIP_REFS = {
    'иммунитет к радиации': 'rad_immunity',
    'иммунитет к яду': 'poison_immunity',
}


def txt(node):
    return re.sub(r'\s+', ' ', node.get_text(' ', strip=True)).strip()


def cells(row):
    out = []
    for td in row.find_all(['td', 'th']):
        out.append((txt(td), int(td.get('colspan', 1))))
    return out


def pairs_from_table(table):
    """Таблица «подписи / значения» построчно: строки идут парами."""
    rows = [cells(tr) for tr in table.find_all('tr')]
    rows = [r for r in rows if r]
    pairs = []
    i = 0
    while i + 1 < len(rows):
        labels, values = rows[i], rows[i + 1]
        vi, wi = 0, 0
        for label, width in labels:
            acc, used = '', 0
            while vi < len(values) and used < width:
                acc = (acc + ' ' + values[vi][0]).strip()
                used += values[vi][1]
                vi += 1
            pairs.append([label, acc])
        i += 2
    return pairs


def pairs_direct(table):
    """Таблица, где каждая строка — пары «подпись | значение» (атрибуты людей)."""
    pairs = []
    for tr in table.find_all('tr'):
        cl = [c[0] for c in cells(tr)]
        for k in range(0, len(cl) - 1, 2):
            if cl[k] and cl[k + 1]:
                pairs.append([cl[k], cl[k + 1]])
    return pairs


def clean_label(label):
    return re.sub(r'\s+', ' ', label).strip(' .:').upper()


def split_resist(value):
    """«6 (Везде)» -> [{"v": "6", "loc": "Везде"}], «Иммунитет» -> как есть."""
    # «6 (Везде)» и «0 (Голова), 3 (Тело), 3 (Руки), 2 (Ноги)» — обе формы
    found = re.findall(r'([^,()]+?)\s*\(([^)]+)\)', value)
    if found:
        return [{'v': v.strip(), 'loc': loc.strip()} for v, loc in found]
    return value


def load_lib_titles():
    """Заголовок особенности -> ключ библиотеки: ловим и чипы, и <li>."""
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               'data/bestiary/traits.json'), encoding='utf-8') as f:
            lib = json.load(f)['traits']
    except (OSError, ValueError, KeyError):
        return {}
    return {clean_label(v.get('title', '')): k for k, v in lib.items()}


LIB_TITLES = load_lib_titles()


def parse_passport(sub_text, issues):
    m = re.search(r'Уровень\s+(\d+)\s*,\s*(.+?)\s*,\s*(.+?)\s*\(\s*(\d+)\s*XP\s*\)',
                  sub_text, re.I)
    if not m:
        issues.append('не разобран паспорт: %r' % sub_text[:80])
        return {'level': '', 'type': '', 'rank': '', 'xp': ''}
    return {'level': m.group(1), 'type': m.group(2), 'rank': m.group(3), 'xp': m.group(4) + ' XP'}


def parse_skills(table, issues):
    skills = []
    for tr in table.find_all('tr'):
        cl = cells(tr)
        if len(cl) == 1 and cl[0][0].upper().startswith('НАВЫК'):
            continue
        texts = [c[0] for c in cl]
        if any('отмеченный навык' in t.lower() for t in texts):
            continue
        for k in range(0, len(texts) - 1, 2):
            name, value = texts[k].strip(), texts[k + 1].strip()
            if not name or not value:
                continue
            tagged = '■' in name or '*' in name
            name = name.replace('■', '').replace('*', '').strip()
            skills.append({'name': name, 'value': value, 'tagged': tagged})
    if len(skills) % 2:
        issues.append('нечётное число навыков (%d) — сноска уйдёт отдельной строкой' % len(skills))
    return skills


def parse_attacks(table, issues):
    attacks = []
    for li in table.find_all('li'):
        raw = txt(li)
        m = re.match(r'(?P<name>[^:]+):\s*(?P<check>.+?)\s*\(\s*ЗУ\s*(?P<zu>\d+)\s*\)\s*,?\s*(?P<rest>.*)$', raw)
        if not m:   # в книге у части атак ЗУ не указан
            m = re.match(r'(?P<name>[^:]+):\s*(?P<check>.+?)\s*,\s*(?P<rest>.*)$', raw)
            zu = ''
            if m:
                issues.append('атака без ЗУ: %r' % m.group('name'))
        else:
            zu = m.group('zu')
        if not m:
            issues.append('не разобрана атака: %r' % raw[:90])
            continue
        rest = m.group('rest').replace('{/CD}', ' ').strip()
        dm = re.match(r'(?P<dmg>\d+)\s*(?P<tail>.*)$', rest)
        dmg, tail = (dm.group('dmg'), dm.group('tail')) if dm else ('', rest)
        parts = [p.strip(' .,') for p in tail.split(',') if p.strip(' .,')]
        attacks.append({
            'name': m.group('name').strip(),
            'check': m.group('check').strip().upper(),
            'zu': zu,
            'dmg': dmg,
            'type': parts[0] if parts else '',
            'tags': parts[1:],
        })
    return attacks


def parse_traits(ul, issues):
    traits = []
    for li in ul.find_all('li', recursive=False):
        if not txt(li) or txt(li).strip().lower() in ('нет', '-'):
            continue
        chip = li.find('span', class_='chip')
        if chip:
            name = txt(chip)
            ref = CHIP_REFS.get(name.lower()) or LIB_TITLES.get(clean_label(name))
            traits.append({'ref': ref} if ref else {'name': name.upper()})
            continue
        raw = txt(li)
        m = re.match(r'^(?P<name>[^:]{2,60}):\s*(?P<text>.+)$', raw)
        if m:
            title = m.group('name').strip()
            key = LIB_TITLES.get(clean_label(title))
            traits.append({'ref': key} if key
                          else {'name': title, 'text': m.group('text').strip()})
        else:
            issues.append('особенность без текста: %r' % raw[:60])
            traits.append({'name': raw})
    return traits


def strip_mode(text):
    text = re.sub(r'^\s*<strong>\s*(ПОТРОШЕНИЕ|ИНВЕНТАРЬ|РАЗБОР|ОБЫСК)\s*:?\s*</strong>\s*',
                  '', text, flags=re.I)
    return re.sub(r'^\s*(ПОТРОШЕНИЕ|ИНВЕНТАРЬ|РАЗБОР|ОБЫСК)\s*:\s*', '', text, flags=re.I)


# У рейдерских статей блок особенностей скопирован от Когтя смерти (ошибка сайта).
# По решению владельца чужие записи вырезаем, рейдерские (Агрессивный, Полон действий,
# Главарь, Варвар) оставляем. Супермутанта не трогаем — он не рейдер.
RAIDERS = {'rejder', 'rejder-boss', 'rejder-psikh', 'rejder-padalshchik', 'rejder-veteran'}
FOREIGN = {'БОЛЬШОЙ', 'ОБОСТРЁННОЕ ВОСПРИЯТИЕ', 'РАЗДИРАНИЕ', 'СЛАБОЕ МЕСТО - ТЕЛО',
           'ИММУНИТЕТ К РАДИАЦИИ', 'ИММУНИТЕТ К ЯДУ'}


def drop_foreign(traits, alias, dropped):
    if alias not in RAIDERS:
        return traits
    keep = []
    for t in traits:
        label = clean_label(t.get('name') or t.get('title') or t.get('ref') or '')
        if t.get('ref') in ('rad_immunity', 'poison_immunity') or label in FOREIGN:
            dropped.append(label or t.get('ref'))
            continue
        keep.append(t)
    return keep


def parse_article(art):
    issues = []
    s = BeautifulSoup(art['introtext'], 'lxml')
    sub = s.select_one('.beast-sub')
    sub_text = txt(sub) if sub else ''
    if not re.search(r'Уровень\s+\d+', sub_text):     # у Рейдера-Босса подзаголовок во вложенных <p>
        whole = re.search(r'Уровень\s+\d+[^<]{0,120}XP\)', s.get_text(' ', strip=True))
        sub_text = whole.group(0) if whole else sub_text
    passport = parse_passport(sub_text, issues)

    img_node = s.select_one('.hero-img img')
    img = img_node.get('src') if img_node else ''

    tables = s.select('table.amod')
    stats_pairs, attrs, resist, extra = [], [], [], []
    vitals = []
    if tables:
        all_pairs = pairs_from_table(tables[0])
        for label, value in all_pairs:
            up = label.upper()
            if up in ('ОЗ', 'ИНИЦИАТИВА', 'ЗАЩИТА', 'ПЕРЕНОСИМЫЙ ВЕС', 'ПЕРЕНОСИМЫЙ  ВЕС',
                      'БОНУС БЛИЖНЕГО БОЯ', 'БОНУС Б.БОЯ', 'ОЧКИ УДАЧИ'):
                if up in ('ОЗ', 'ИНИЦИАТИВА', 'ЗАЩИТА'):
                    vitals.append([up, value])
                else:
                    extra.append([clean_label(label), value])
            elif 'СУ' in up:
                resist.append([clean_label(label), split_resist(value)])
            else:
                attrs.append([clean_label(label), value])
    if not vitals:
        issues.append('не найдены ОЗ/инициатива/защита')

    attacks = []
    if len(tables) > 1:
        attacks = parse_attacks(tables[1], issues)

    skills = []
    if len(tables) > 2:
        # у людей: 3-я таблица — атрибуты, 4-я — навыки
        attrs = [[clean_label(p[0]), p[1]] for p in pairs_direct(tables[2])] or attrs
    if len(tables) > 3:
        skills = parse_skills(tables[3], issues)

    traits = []
    feats = s.select_one('.beast-feats')
    if feats:
        traits = parse_traits(feats, issues)

    loot = ''
    inv = s.select_one('.beast-inv')
    if inv:
        parts = []
        for li in inv.find_all('li', recursive=False):
            parts.append(strip_mode(li.decode_contents().strip()))
        loot = ' '.join(parts)

    descr = s.select_one('.descr')
    lore = descr.decode_contents().strip() if descr else ''

    dropped = []
    traits = drop_foreign(traits, art['alias'], dropped)

    return {
        'alias': art['alias'],
        'name': art['title'],
        'passport': passport,
        'img': '/images/hero/%s.webp' % art['alias'] if img else '',
        'vitals': vitals,
        'attrs': attrs,
        'skills': skills,
        'resist': resist,
        'extra': extra,
        'attacks': attacks,
        'traits': traits,
        'loot': loot,
        'lore': lore,
        '_source': {'id': int(art['id']), 'catid': int(art['catid'])},
        '_issues': issues,
        '_dropped': dropped,
    }


def main():
    with open(RAW, encoding='utf-8') as f:
        raw = json.load(f)
    os.makedirs(OUTDIR, exist_ok=True)
    total_issues = 0
    for art in raw:
        card = parse_article(art)
        if not card['img']:
            card['_issues'].append('нет картинки в старом HTML')
        path = os.path.join(OUTDIR, card['alias'] + '.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(card, f, ensure_ascii=False, indent=1)
        n = len(card['_issues'])
        total_issues += n
        print('%-24s %-22s атаки=%d навыки=%d особенности=%d замечаний=%d'
              % (card['alias'][:24], card['name'][:22], len(card['attacks']),
                 len(card['skills']), len(card['traits']), n))
        for i in card['_issues']:
            print('   · ' + i)
    print('\nвсего файлов: %d, замечаний: %d' % (len(raw), total_issues))


if __name__ == '__main__':
    main()
