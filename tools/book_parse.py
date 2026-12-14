# -*- coding: utf-8 -*-
"""book_parse.py — бестиарий из книги (docx/«.md»-обёртка), постранично.

В файле нет таблиц и координат: абзацы идут почти в порядке страниц, но две
колонки и плавающие блоки перемешаны. Поэтому:
  1) режем поток на страницы (футеры «Глава Десятая» / «342 FALLOUT», номера);
  2) внутри страницы режем на существ по заголовкам КАПСОМ;
  3) значения берём от ЯРЛЫКОВ, а не по порядку: для каждого ярлыка берём
     ближайшее число/токен ПОСЛЕ него — так «плавающий» порядок не мешает.

ЗУ (значение уклонения) берётся только из скобок атаки и никогда не считается
из атрибутов: в книге ЗУ ≠ АТРИБУТ + НАВЫК (Коготь смерти: ТОЛЧОК при ТЕЛО 9 и
Б.БОЙ 5 имеет ЗУ 6).

  python3 -m tools.book_parse <файл> [--out data/book] [--quiet]
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data/book')

SUBTITLE_RE = re.compile(r'^Уровень\s+(?P<level>\d+),\s*(?P<type>.+?),\s*(?P<rank>.+?)'
                         r'\s*\((?P<xp>\d+)\s*XP\)', re.I)
ATTACK_RE = re.compile(r'^ƒ\s*(?P<name>[^:]{2,60}?):\s*(?P<check>[^(]{2,60}?)\s*'
                       r'\(ЗУ\s*(?P<zu>\d+)\)\s*,?\s*(?P<rest>.*)$')
TRAIT_RE = re.compile(r'^ƒ\s*(?P<name>[^:]{2,80}?):\s*(?P<text>.*)$')
DMG_RE = re.compile(r'^(?P<dmg>\d+)\s*D(?P<rest>.*)$')
PAGE_FOOT = re.compile(r'^(\d{3}\s+FALLOUT|Глава\s+(Десятая|Одиннадцатая)|\d{3}$)')
SECTIONS = {'АТАКИ', 'ОСОБЕННОСТИ', 'ИНВЕНТАРЬ', 'НАВЫКИ', 'СОПРОТИВЛЕНИЯ'}
NOT_NAME = SECTIONS | {'ТЕЛО', 'РАЗУМ', 'Б.БОЙ', 'Д.БОЙ', 'ПРОЧЕЕ', 'ОЗ', 'ИНИЦИАТИВА',
                       'ЗАЩИТА', 'СИЛ', 'ВОС', 'ВЫН', 'ХАР', 'ИНТ', 'ЛОВ', 'УДЧ',
                       'ФИЗ. СУ', 'ЭНЕРГО. СУ', 'РАД. СУ', 'ЯД СУ', 'C', 'D'}
ATTR_LABELS = {
    'human': ['СИЛ', 'ВОС', 'ВЫН', 'ХАР', 'ИНТ', 'ЛОВ', 'УДЧ'],
    'creature': ['ТЕЛО', 'РАЗУМ', 'Б.БОЙ', 'Д.БОЙ', 'ПРОЧЕЕ'],
}
VITALS = ['ОЗ', 'ИНИЦИАТИВА', 'ЗАЩИТА']
RESIST = ['ФИЗ. СУ', 'ЭНЕРГО. СУ', 'РАД. СУ', 'ЯД СУ']
NUMISH = re.compile(r'^(\d+|—|–|-|Иммунитет|ИММУНИТЕТ)$', re.I)


def read_paras(path):
    import docx
    if path.endswith('.md'):
        import shutil
        import tempfile
        tmp = os.path.join(tempfile.gettempdir(), '_book.docx')
        shutil.copy(path, tmp)
        path = tmp
    return [p.text.strip() for p in docx.Document(path).paragraphs]


def norm(p):
    return re.sub(r'\s+', ' ', p).strip()


def split_pages(paras):
    pages, cur = [], []
    for p in paras:
        cur.append(p)
        if PAGE_FOOT.match(norm(p)):
            pages.append(cur)
            cur = []
    if cur:
        pages.append(cur)
    return pages


SECTION_WORDS = {'ЖИВОТНЫЕ И НАСЕКОМЫЕ', 'МУТИРОВАВШИЕ ГУМАНОИДЫ', 'РОБОТЫ', 'СУПЕРМУТАНТЫ',
                 'СИНТЫ', 'СИНТЫ 3-ГО ПОКОЛЕНИЯ', 'ТУРЕЛИ', 'БРАТСТВО СТАЛИ', 'ГУЛИ',
                 'SPECIAL ABILITIES', 'НЕТ', 'ИЛИ', 'ПЕРЕНОСИМЫЙ ВЕС БОНУС Б.БОЯ ОЧКИ УДАЧИ'}

LABEL_WORDS = {'Б.БОЯ', 'ПЕРЕНОСИМЫЙ', 'БОНУС', 'ОЧКИ', 'УДАЧИ','ТЕЛО', 'РАЗУМ', 'Б.БОЙ', 'Д.БОЙ', 'ПРОЧЕЕ', 'ОЗ', 'ИНИЦИАТИВА', 'ЗАЩИТА',
               'СИЛ', 'ВОС', 'ВЫН', 'ХАР', 'ИНТ', 'ЛОВ', 'УДЧ', 'ФИЗ.', 'ЭНЕРГО.', 'РАД.',
               'ЯД', 'СУ', 'ЭНЕРГО', 'РАД', 'ПЕРЕНОСИМЫЙ', 'ВЕС', 'БОНУС', 'БЛИЖНЕГО',
               'БОЯ', 'ОЧКИ', 'УДАЧИ', 'C', 'D'}


def is_name(p):
    s = norm(p)
    if not s or len(s) < 2 or len(s) > 60:
        return False
    if s in NOT_NAME or s.upper() in NOT_NAME:
        return False
    if s.startswith('ƒ'):
        return False
    if s.upper() in SECTION_WORDS or re.match(r'^[A-ZА-Я]\.?$', s) or s.endswith(').') or ' .' in s:
        return False
    if len(re.findall(r'[A-Za-zА-Яа-я]{4,}', s)) < 1:
        return False
    toks = s.split()
    if all(t.upper() in LABEL_WORDS for t in toks):
        return False          # это строка ярлыков, не существо
    if re.search(r'\d', s) and not re.search(r'[A-Za-zА-Яа-я]{4}', s):
        return False
    letters = [c for c in s if c.isalpha()]
    if not letters:
        return False
    up = sum(1 for c in letters if c.isupper())
    if up < len(letters) * 0.9:
        return False
    return not re.match(r'^(Уровень|\d)', s)


def tokens(p):
    return norm(p).split()


def collect(paras, labels, window=18):
    """Значения для набора ярлыков.

    Две формы записи в книге:
      • ярлыки в одну строку, значения — следующей строкой («5 5 3 — 2»);
      • ярлык — отдельный абзац, значение — ближайшее число после него.
    """
    # форма 1: строка-ярлык
    for i, p in enumerate(paras):
        toks = tokens(p)
        if len(toks) >= 2 and all(t.upper() in [l.upper() for l in labels] for t in toks):
            order = [t.upper() for t in toks]
            for j in range(i + 1, min(i + window, len(paras))):
                vals = tokens(paras[j])
                if (len(vals) == len(order) and all(NUMISH.match(v) for v in vals)):
                    return [[lab, v] for lab, v in zip(order, vals)]
    # форма 2: ярлык — отдельный абзац
    out, cursor = [], 0
    for lab in labels:
        found = None
        for i in range(cursor, len(paras)):
            if lab in [t.upper() for t in tokens(paras[i])]:
                for j in range(i + 1, min(i + window, len(paras))):
                    vals = tokens(paras[j])
                    if len(vals) == 1 and NUMISH.match(vals[0]):
                        found = (lab, vals[0])
                        cursor = j
                        break
                if found:
                    break
        if found:
            out.append(list(found))
    return out


def value_after(paras, label, start=0, single=True):
    """Ближайший токен-значение после ярлыка."""
    for i in range(start, len(paras)):
        if norm(paras[i]) == label or norm(paras[i]).startswith(label + ' '):
            for j in range(i + 1, min(i + 14, len(paras))):
                t = norm(paras[j])
                if not t:
                    continue
                if single:
                    if NUMISH.match(t):
                        return t, j
                    if ATTACK_RE.match(t) or TRAIT_RE.match(t) or t in SECTIONS:
                        break
                else:
                    toks = t.split()
                    if toks and all(NUMISH.match(x) for x in toks) and len(toks) == single:
                        return toks, j
            break
    return (None, None) if single else ([], None)


def row_values(paras, first_label, count):
    """Строка вида «5 5 3 — 2» после строки-ярлыка «ТЕЛО РАЗУМ Б.БОЙ …»."""
    for i, p in enumerate(paras):
        if norm(p).startswith(first_label):
            for j in range(i + 1, min(i + 16, len(paras))):
                toks = norm(paras[j]).split()
                if len(toks) == count and all(NUMISH.match(x) for x in toks):
                    return toks
    return []


def parse_block(paras, name, issues):
    card = {'name': name, 'attrs': [], 'vitals': [], 'resist': [], 'extra': [],
            'skills': [], 'attacks': [], 'traits': [], 'loot': '', 'lore': ''}
    sub = next((p for p in paras if SUBTITLE_RE.match(norm(p))), None)
    if sub:
        m = SUBTITLE_RE.match(norm(sub))
        card['passport'] = {'level': int(m.group('level')),
                            'type': re.sub(r'\s+', ' ', m.group('type')).strip(),
                            'rank': re.sub(r'\s+', ' ', m.group('rank')).strip(),
                            'xp': '%s XP' % m.group('xp')}
    else:
        issues.append('нет подзаголовка «Уровень …»')

    human = any(norm(p).startswith('СИЛ ВОС ВЫН') or norm(p) == 'СИЛ' for p in paras)
    labels = ATTR_LABELS['human'] if human else ATTR_LABELS['creature']
    card['kind'] = 'human' if human else 'creature'

    card['attrs'] = collect(paras, labels)
    if len(card['attrs']) != len(labels):
        issues.append('атрибуты %d/%d' % (len(card['attrs']), len(labels)))

    card['vitals'] = collect(paras, VITALS)
    if len(card['vitals']) != 3:
        issues.append('витали %d/3' % len(card['vitals']))
    card['resist'] = collect(paras, RESIST)
    if len(card['resist']) != 4:
        issues.append('СУ %d/4' % len(card['resist']))
    if card['kind'] == 'human':
        card['extra'] = collect(paras, ['ПЕРЕНОСИМЫЙ ВЕС', 'БОНУС Б.БОЯ', 'ОЧКИ УДАЧИ'])

    # атаки: имя + проверка + ЗУ, урон — ближайшее «N D» после строки атаки
    for i, p in enumerate(paras):
        t = norm(p)
        m = ATTACK_RE.match(t)
        if m:
            dmg = ''
            for frag in paras[i + 1:i + 4]:
                dm = DMG_RE.match(norm(frag))
                if dm:
                    dmg = dm.group('dmg')
                    break
            card['attacks'].append({
                'name': m.group('name').strip().upper(),
                'check': re.sub(r'\s+', ' ', m.group('check')).strip().upper(),
                'zu': m.group('zu'), 'dmg': dmg,
                'type': m.group('rest').strip().rstrip(','), 'tags': [],
            })
            continue
        m = TRAIT_RE.match(t)
        if m:
            tt = m.group('name').strip()
            if tt.upper() in ('ПОТРОШЕНИЕ', 'ИНВЕНТАРЬ', 'РАЗБОР', 'ОБЫСК'):
                card['loot'] = (tt + ': ' + m.group('text')).strip()
                continue
            card['traits'].append({'name': tt.upper(), 'text': m.group('text').strip()})

    # висячие фрагменты (текст, порванный иконками) — отметим, чтобы проверить
    for p in paras:
        t = norm(p)
        if (len(t) > 40 and not t.startswith('ƒ') and not SUBTITLE_RE.match(t)
                and not card['lore'] and not PAGE_FOOT.match(t)):
            card['lore'] = t
        if t.endswith(',') or t.startswith('повреждения от') or t.startswith('радиации'):
            issues.append('возможен разрыв текста: %r' % t[:40])
    return card


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        print(__doc__)
        return 2
    out_dir = OUT
    if '--out' in sys.argv:
        out_dir = sys.argv[sys.argv.index('--out') + 1]
    paras = read_paras(args[0])
    pages = split_pages(paras)
    os.makedirs(out_dir, exist_ok=True)

    # блоки существ: заголовок КАПСОМ → до следующего заголовка
    blocks = []          # (page_no, [paras])
    for pno, page in enumerate(pages, 1):
        idx = [i for i, p in enumerate(page) if is_name(p)]
        for n, i in enumerate(idx):
            start = i
            end = idx[n + 1] if n + 1 < len(idx) else len(page)
            blocks.append((pno, page[start:end], norm(page[i])))

    merged = []
    for pno, blk, name in blocks:
        has_sub = any(SUBTITLE_RE.match(norm(p)) for p in blk)
        if merged and not has_sub:
            merged[-1] = (merged[-1][0], merged[-1][1] + blk, merged[-1][2])
        else:
            merged.append((pno, blk, name))
    blocks = merged

    report, cards = [], []
    for n, (pno, blk, name) in enumerate(blocks, 1):
        issues = []
        card = parse_block(blk, name, issues)
        card['_book'] = {'page': pno, 'block': n}
        card['_issues'] = issues
        fn = os.path.join(out_dir, 'book-%02d.json' % n)
        with open(fn, 'w', encoding='utf-8') as f:
            json.dump(card, f, ensure_ascii=False, indent=2)
        cards.append(card)
        p = card.get('passport') or {}
        report.append((n, pno, name[:24], p.get('level'), p.get('type', '')[:24],
                       len(card['attrs']), len(card['attacks']), len(card['traits']),
                       len(card['vitals']), len(card['resist']), len(issues)))

    print('%-4s %-4s %-24s %-3s %-24s %-4s %-4s %-4s %-4s %-4s %s' %
          ('#', 'стр', 'имя', 'ур', 'тип', 'атр', 'атк', 'ос', 'оз', 'су', 'пробл'))
    for r in report:
        print('%-4d %-4d %-24s %-3s %-24s %-4d %-4d %-4d %-4d %-4d %d' % r)
    print('\nблоков: %d, страниц: %d' % (len(blocks), len(pages)))
    bad = sum(1 for c in cards if c['_issues'])
    print('с замечаниями: %d' % bad)
    return 0


if __name__ == '__main__':
    sys.exit(main())
