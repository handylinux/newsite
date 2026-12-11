# -*- coding: utf-8 -*-
"""compare_recipes.py — сверка книги (overrides/book-recipes.json) и companion
(overrides/recipes-dump.json). Книга приоритет.

Сопоставление идёт в два прохода:
1) точное совпадение нормализованного названия внутри категории;
2) difflib (cutoff 0.86) по остатку.
Для модификаций оружия, где книга называет слот подгруппой («СТВОЛ
СТРЕЛКОВОГО ОРУЖИЯ» + «Укороченный»), при неоднозначности выбирается вариант,
в id которого есть маркер слота (barrel, receiver, grip, stock, muzzle, scope).

Выход: datacache/recipes-book-vs-companion.json, docs/recipes-book-diff.md
"""
import difflib
import json
import os
import re
import unicodedata
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# раздел книги -> категория companion
SECTION_TO_CAT = {
    'ХИМИЧЕСКАЯ ЛАБОРАТОРИЯ': ['chems'],
    'ВЗРЫВЧАТКА': ['explosives'],
    'ШПРИЦЫ ДЛЯ ИНЪЕКЦИОННОГО КАРАБИНА': ['chems'],
    'СТАНЦИЯ ПРИГОТОВЛЕНИЯ ПИЩИ': ['food', 'drinks'],
    'ВЕРСТАК': ['food', 'drinks'],
    'ВЕРСТАК ДЛЯ БРОНИ': ['armor'],
    'СТАНЦИЯ ОБСЛУЖИВАНИЯ СИЛОВОЙ БРОНИ': ['armor', 'power_armor'],
    'ОРУЖЕЙНЫЙ ВЕРСТАК': ['weapons'],
    'ВЕРСТАК ДЛЯ РОБОТОВ': ['robot', 'armor'],
}

# расхождения терминов: в книге -> в companion (книга приоритет)
TERM_MAP = {
    'стимпак': 'стимулятор',
    'разбавленный стимпак': 'стимулятор разбавленный',
    'разбавленный антирадин': 'антирадин разбавленный',
    'разбавленный рад-x': 'рад-х разбавленный',
    'апельсиновые ментаты': 'оранжевые ментаты',
    'слюна скито': 'слюна кровокрыса',
    'ярость': 'фьюри',
    'реактивное топливо': 'винтовое топливо',
    'перегрузка': 'овердрайв',
    'психовинт': 'психо винт',
    'ультравинт': 'ультра винт',
    'кекс из болотника': 'пирог из болотника',
    'отбивная из гончей мутанта': 'отбивные из собачатины',
    'чашка лапши': 'миска лапши',
    'импульсная мина': 'pulse mine',
    'баффтаты': 'бафтаты',
}

CAT_RU = {'chems': 'препараты', 'explosives': 'взрывчатка', 'food': 'еда',
          'drinks': 'напитки', 'ammo': 'боеприпасы', 'weapons': 'оружие и моды',
          'armor': 'броня и моды', 'robot': 'роботы'}

SLOT_TOKENS = {
    'РЕСИВЕР': ('receiver', 'reciever'),
    'СТВОЛ': ('barrel',),
    'РУКОЯТЬ': ('grip',),
    'ЛОЖА': ('stock',),
    'ДУЛО': ('muzzle',),
    'ПРИЦЕЛ': ('scope', 'sight', 'reflex'),
    'КОНДЕНСАТОР': ('capacitor',),
    'КАМЕРА': ('camera', 'charge'),
}

MATERIAL_ALIASES = {'обычный материал': 'обычные материалы',
                    'необычный материал': 'необычные материалы',
                    'редкий материал': 'редкие материалы'}


def norm(s):
    s = unicodedata.normalize('NFKC', s or '').lower().replace('ё', 'е')
    s = re.sub(r'[«»"“”\'’`()\[\].,:;!?—–-]', ' ', s)
    s = s.replace('!', ' ')
    return re.sub(r'\s+', ' ', s).strip()


NUM_WORDS = {'одно': '1', 'двух': '2', 'трёх': '3', 'трех': '3', 'четырёх': '4',
             'четырех': '4', 'пяти': '5', 'шести': '6', 'семи': '7', 'восьми': '8',
             'девяти': '9', 'десяти': '10', 'двойной': '2', 'тройной': '3'}
SLOT_WORDS = {'ресивер', 'ствол', 'рукоять', 'ложа', 'дуло', 'прицел', 'прицелы',
              'конденсатор', 'камера', 'зарядный', 'калибра', 'калибр', 'оружия',
              'стрелкового', 'энергооружия', 'модификация', 'модификации', 'для'}


def key_variants(name):
    """Варианты нормализованного названия для сопоставления."""
    base = norm(name)
    out = {base}
    digits = ' '.join(NUM_WORDS.get(w, w) for w in base.split())
    out.add(digits)
    stripped = ' '.join(w for w in digits.split() if w not in SLOT_WORDS)
    out.add(stripped)
    out.add(re.sub(r'\s+', '', stripped))
    return {v for v in out if v}


def mat_key(m):
    name = norm(m.get('name') or m.get('name_ru') or m.get('itemId') or '')
    name = MATERIAL_ALIASES.get(name, name)
    cnt = m.get('count')
    return (name, cnt)


def slot_of(book_recipe):
    sub = (book_recipe.get('subgroup') or '').upper()
    for key, tokens in SLOT_TOKENS.items():
        if key in sub:
            return tokens
    return ()


def main():
    book = json.load(open(os.path.join(ROOT, 'overrides/book-recipes.json'), encoding='utf-8'))
    comp = json.load(open(os.path.join(ROOT, 'overrides/recipes-dump.json'), encoding='utf-8'))
    book_rows = book['recipes']
    comp_rows = comp['recipes']

    comp_by_cat = defaultdict(list)
    for r in comp_rows:
        comp_by_cat[r['category']].append(r)
    comp_by_name = defaultdict(list)
    for r in comp_rows:
        comp_by_name[norm(r.get('name_ru'))].append(r)

    used = set()

    def comp_variants(c):
        vs = set()
        vs |= key_variants(c.get('name_ru'))
        ident = re.sub(r'[_-]+', ' ', c['id']).lower()
        vs.add(ident)
        vs.add(re.sub(r'[^a-z0-9. ]', '', ident))
        return vs

    matched = []
    for b in book_rows:
        cats = SECTION_TO_CAT.get(b['section']) or []
        pool = [c for cats_ in cats for c in comp_by_cat.get(cats_, []) if id(c) not in used]
        if not pool:
            matched.append((b, None))
            continue
        bvars = key_variants(b['name'])
        alias = TERM_MAP.get(norm(b['name']))
        if alias:
            bvars |= key_variants(alias)
        tokens = slot_of(b)
        best, best_score = None, 0.0
        for c in pool:
            score = 0.0
            for bv in bvars:
                for cv in comp_variants(c):
                    r = difflib.SequenceMatcher(None, bv, cv).ratio()
                    score = max(score, r)
                    if bv == cv:
                        score = max(score, 1.0)
            if tokens:
                hay = c['id'].lower() + ' ' + (c.get('name_ru') or '').lower()
                if any(tok in hay for tok in tokens):
                    score += 0.12
            if score > best_score:
                best, best_score = c, score
        matched.append((b, best if best_score >= 0.90 else None))
        if best_score >= 0.90:
            used.add(id(best))

    diffs = []
    for b, c in matched:
        if not c:
            continue
        issues = []
        if b['complexity'] and c['check'].get('complexity') is not None and \
                str(b['complexity']).rstrip('+') != str(c['check']['complexity']).rstrip('+'):
            issues.append('сложность: книга %s, companion %s'
                          % (b['complexity'], c['check']['complexity']))
        if b['materials']:
            bm = sorted(mat_key(m) for m in b['materials'])
            cm = sorted(mat_key(m) for m in c['materials'])
            if bm != cm:
                fmt = lambda xs: ', '.join('%s×%s' % (x[0], x[1] if x[1] is not None else '—')
                                           for x in xs)
                issues.append('материалы: книга %s | companion %s' % (fmt(bm), fmt(cm)))
        if b['perks']:
            bp = sorted(norm(p) for p in b['perks'])
            cp = sorted(norm(p.get('name_ru') or p.get('id')) for p in c['check'].get('perks') or [])
            if bp != cp:
                issues.append('перки: книга %s | companion %s' % (bp, cp))
        if b['skill'] and c['check'].get('skill_ru') and norm(b['skill']) != norm(c['check']['skill_ru']):
            issues.append('навык: книга %s | companion %s' % (b['skill'], c['check']['skill_ru']))
        if b['rarity'] and c['check'].get('rarity_ru') and \
                norm(b['rarity']) != norm(c['check']['rarity_ru']):
            issues.append('редкость: книга %s | companion %s'
                          % (b['rarity'], c['check']['rarity_ru']))

        if issues:
            diffs.append({'name': b['name'], 'book_section': b['section'],
                          'book_subgroup': b['subgroup'], 'page': b['page'],
                          'comp_id': c['id'], 'comp_name': c.get('name_ru'),
                          'issues': issues})

    book_only = [b for b, c in matched if not c]
    term_hits = [{'book': b['name'], 'comp': c.get('name_ru'), 'comp_id': c['id']}
                 for b, c in matched if c and norm(b['name']) != norm(c.get('name_ru'))
                 and c.get('name_ru')]
    comp_only = [r for r in comp_rows if id(r) not in used]

    out = {
        'schema': 'f2d20.recipes-book-vs-companion/v2',
        'book_source': book['source'],
        'book_recipes': len(book_rows),
        'companion_recipes': len(comp_rows),
        'matched': sum(1 for _, c in matched if c),
        'book_only': [{'name': b['name'], 'section': b['section'],
                       'subgroup': b['subgroup'], 'page': b['page'],
                       'complexity': b['complexity']} for b in book_only],
        'companion_only': [{'id': r['id'], 'category': r['category'],
                            'name_ru': r.get('name_ru')} for r in comp_only],
        'term_diffs': term_hits,
        'diffs': diffs,
    }
    json.dump(out, open(os.path.join(ROOT, 'datacache/recipes-book-vs-companion.json'), 'w',
                        encoding='utf-8'), ensure_ascii=False, indent=1)

    print('в книге: %d, в companion: %d, сопоставлено: %d'
          % (out['book_recipes'], out['companion_recipes'], out['matched']))
    print('только в книге: %d; только в companion: %d; с расхождениями: %d'
          % (len(book_only), len(comp_only), len(diffs)))

    # отчёт для владельца
    by_cat = defaultdict(list)
    for r in comp_only:
        by_cat[r['category']].append(r)
    by_sec = defaultdict(list)
    for b in book_only:
        by_sec[b['section']].append(b)

    lines = []
    lines.append('# Сверка рецептов: книга правил против companion\n')
    lines.append('Источник книги: %s.\n' % book['source'])
    lines.append('| | книга | companion |')
    lines.append('|---|---|---|')
    lines.append('| всего рецептов | %d | %d |' % (len(book_rows), len(comp_rows)))
    lines.append('| сопоставлено | %d | %d |' % (out['matched'], out['matched']))
    lines.append('| нет пары | %d | %d |' % (len(book_only), len(comp_only)))
    lines.append('| расхождений в полях | %d | |' % len(diffs))
    lines.append('')
    lines.append('Книга приоритет: где данные расходятся, верно то, что напечатано в книге.\n')

    lines.append('## Термины: книга ≠ companion (%d)\n' % len(term_hits))
    lines.append('Названия расходятся, рецепт один и тот же. В работе используем термин книги.\n')
    for t in term_hits:
        lines.append('- %s → %s (`%s`)' % (t['book'], t['comp'], t['comp_id']))
    lines.append('')

    lines.append('## Только в книге (%d)\n' % len(book_only))
    for sec, rows in sorted(by_sec.items(), key=lambda kv: -len(kv[1])):
        lines.append('**%s** — %d' % (sec, len(rows)))
        lines.append('')
        for b in rows:
            sub = (' / ' + b['subgroup']) if b['subgroup'] else ''
            lines.append('- %s%s — сл. %s, стр. %s' % (b['name'], sub, b['complexity'], b['page']))
        lines.append('')

    lines.append('## Только в companion (%d)\n' % len(comp_only))
    for cat, rows in sorted(by_cat.items(), key=lambda kv: -len(kv[1])):
        lines.append('**%s (%s)** — %d' % (CAT_RU.get(cat, cat), cat, len(rows)))
        lines.append('')
        for r in rows:
            lines.append('- %s — `%s`' % (r.get('name_ru'), r['id']))
        lines.append('')

    lines.append('## Расхождения в полях (%d)\n' % len(diffs))
    lines.append('Показаны только рецепты, у которых поля не совпали; '
                 'источник истины — книга.\n')
    for d in diffs:
        lines.append('### %s — стр. %s' % (d['name'], d['page']))
        lines.append('companion: `%s`' % d['comp_id'])
        for i in d['issues']:
            lines.append('- %s' % i)
        lines.append('')

    path = os.path.join(ROOT, 'docs/recipes-book-diff.md')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('отчёт:', os.path.relpath(path, ROOT))


if __name__ == '__main__':
    main()
