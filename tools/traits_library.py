# -*- coding: utf-8 -*-
"""traits_library.py — единая библиотека особенностей из книги.

Особенности расписываются полностью (ничего не обрезаем), а имя существа
заменяется на {name}: одна запись обслуживает всех, кто носит ту же особенность.

  python3 -m tools.traits_library <книга.docx|.md> [--write] [--report]

Текст особенности в книге разорван на абзацы и перемешан с ярлыками и числами
(две колонки), поэтому собираем так: абзац «ƒ ИМЯ: текст» + все текстовые
фрагменты до следующей «ƒ» или до следующего заголовка существа, выбрасывая
ярлыки, числа, названия секций и колонтитулы. Из всех вхождений одной
особенности берём самое полное.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data/bestiary/traits.json')

TRAIT_RE = re.compile(r'^ƒ\s*(?P<name>[^:]{2,80}?):\s*(?P<text>.*)$')
ATTACK_RE = re.compile(r'\(ЗУ\s*\d+\)')
LOOT_NAMES = ('ПОТРОШЕНИЕ', 'ИНВЕНТАРЬ', 'РАЗБОР', 'ОБЫСК')
SECTIONS = {'АТАКИ', 'ОСОБЕННОСТИ', 'ИНВЕНТАРЬ', 'НАВЫКИ', 'ATTACKS', 'SPECIAL ABILITIES'}
LABELS = {'ТЕЛО', 'РАЗУМ', 'Б.БОЙ', 'Д.БОЙ', 'ПРОЧЕЕ', 'ОЗ', 'ИНИЦИАТИВА', 'ЗАЩИТА',
          'СИЛ', 'ВОС', 'ВЫН', 'ХАР', 'ИНТ', 'ЛОВ', 'УДЧ', 'ФИЗ.', 'ЭНЕРГО.', 'РАД.',
          'ЯД', 'СУ', 'C', 'D', 'C.', 'D.'}
NUM_ROW = re.compile(r'^[\d—–\-]+(?:\s+[\d—–\-]+)*$')
FOOT = re.compile(r'^(\d{3}\s+FALLOUT|Глава\s+\w+|\d{3}$|ВОЛТ-ТЕК.*)$')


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


def is_label(p):
    toks = norm(p).split()
    return bool(toks) and all(t.upper() in LABELS for t in toks)


def is_heading(p):
    """Заголовок существа: КАПСОМ, не секция, не ярлык, не ƒ."""
    s = norm(p)
    if not (3 <= len(s) <= 60) or s.startswith('ƒ') or s in SECTIONS:
        return False
    if is_label(s) or NUM_ROW.match(s) or FOOT.match(s):
        return False
    letters = [c for c in s if c.isalpha()]
    return bool(letters) and sum(1 for c in letters if c.isupper()) >= len(letters) * 0.9


def decline(name):
    """Формы названия для подстановки: именительный + частые падежи."""
    words = name.split()
    first, tail = words[0], words[1:]
    forms = {name}
    low = first.lower()
    if low.endswith('ь'):
        stem = first[:-1]
        ends = ['я', 'ю', 'ем', 'е']
        forms |= {' '.join([stem + e] + tail) for e in ends}
    elif low.endswith(('а', 'я')):
        stem = first[:-1]
        ends = ['ы', 'и', 'е', 'у', 'ой']
        forms |= {' '.join([stem + e] + tail) for e in ends}
    elif low.endswith(('й', 'о', 'е')):
        stem = first[:-1]
        forms |= {' '.join([stem + e] + tail) for e in ('я', 'ю', 'ем', 'е')}
    else:                                    # твёрдая основа
        ends = ['а', 'у', 'ом', 'е']
        forms |= {' '.join([first + e] + tail) for e in ends}
    return {f for f in forms if f}


def collect(paras):
    occ = []          # (owner, title, text)
    owner = None
    for i, p in enumerate(paras):
        s = norm(p)
        if not s:
            continue
        if is_heading(p):
            owner = s
            continue
        m = TRAIT_RE.match(s)
        if not m or ATTACK_RE.search(s):
            continue
        title = m.group('name').strip()
        if title.upper() in LOOT_NAMES or title.upper() in SECTIONS:
            continue
        parts = [m.group('text').strip()]
        for q in paras[i + 1:]:
            t = norm(q)
            if not t:
                continue
            if t.startswith('ƒ') or t in SECTIONS or is_heading(q):
                break
            if is_label(t) or NUM_ROW.match(t) or FOOT.match(t):
                continue
            parts.append(t)
        text = ' '.join(x for x in parts if x).strip()
        occ.append((owner, title, text))
    return occ


def to_placeholder(text, owner):
    if not owner:
        return text
    for form in sorted(decline(owner), key=len, reverse=True):
        text = re.sub(r'(?<!\w)' + re.escape(form) + r'(?!\w)', '{name}', text, flags=re.I)
    return text


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        print(__doc__)
        return 2
    occ = collect(read_paras(args[0]))
    best = {}
    for owner, title, text in occ:
        key = re.sub(r'[^а-яёa-z0-9]+', '_', title.lower().replace('ё', 'е')).strip('_')
        key = key.replace('_', '_')[:40]
        cand = to_placeholder(text, owner)
        if key not in best or len(cand) > len(best[key]['text']):
            best[key] = {'title': title.upper(), 'text': cand, 'owner': owner}

    lib = {'_format': 'Особенности: {name} подставляется названием существа. '
                      'Из карточки ссылаемся {"ref": "<ключ>"}.',
           'traits': {}}
    problems = []
    for key, v in sorted(best.items(), key=lambda kv: kv[1]['title']):
        lib['traits'][key] = {'title': v['title'], 'text': v['text']}
        if not v['text'].endswith(('.', '!', '?')):
            problems.append((v['title'], 'текст не закончен', v['text'][-60:]))
        if '{name}' not in v['text'] and len(v['text']) > 60:
            problems.append((v['title'], 'нет {name}', v['text'][:60]))
    if '--write' in sys.argv:
        json.dump(lib, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
        print('записано: %s (%d особенностей)' % (OUT, len(lib['traits'])))
    for key, v in lib['traits'].items():
        print('%-28s %-34s %4d зн. %s' % (key[:28], v['title'][:34], len(v['text']),
                                          '' if '{name}' in v['text'] else '← без {name}'))
    print('\nособенностей: %d, вхождений в книге: %d' % (len(lib['traits']), len(occ)))
    for p in problems:
        print('  ! %-24s %s … %s' % (p[0][:24], p[1], p[2]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
