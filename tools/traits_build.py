# -*- coding: utf-8 -*-
"""traits_build.py — библиотека особенностей только для наших существ.

Берём особенности, которые реально стоят в карточках, находим их в книге
(особенность + продолжение текста), самое полное вхождение превращаем в запись
с {name} вместо названия существа и раскладываем в data/bestiary/traits.json.

  python3 -m tools.traits_build <книга> [--write]
"""
import json
import os
import re
import sys

from tools.traits_library import (LABELS, NUM_ROW, FOOT, SECTIONS, TRAIT_RE, ATTACK_RE,
                                  LOOT_NAMES, read_paras, norm, is_label, decline)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data/bestiary')
OUT = os.path.join(DATA, 'traits.json')


def key_of(title):
    k = title.lower().replace('ё', 'е')
    k = re.sub(r'[^а-яa-z0-9]+', '_', k).strip('_')
    return k


def heading_name(p):
    s = norm(p)
    if not (3 <= len(s) <= 60) or s.startswith('ƒ') or s in SECTIONS:
        return None
    if is_label(s) or NUM_ROW.match(s) or FOOT.match(s) or len(s.split()) > 6:
        return None
    letters = [c for c in s if c.isalpha()]
    if not letters or sum(1 for c in letters if c.isupper()) < len(letters) * 0.9:
        return None
    return s


def harvest(paras):
    """[(owner, title, text)] — особенность + продолжения до следующей ƒ/заголовка."""
    out, owner = [], None
    for i, p in enumerate(paras):
        s = norm(p)
        if not s:
            continue
        h = heading_name(p)
        if h:
            owner = h
            continue
        m = TRAIT_RE.match(s)
        if not m or ATTACK_RE.search(s):
            continue
        title = m.group('name').strip()
        if title.upper() in LOOT_NAMES or title.upper() in SECTIONS:
            continue
        parts = [m.group('text').strip()]
        for q in paras[i + 1:i + 40]:
            t = norm(q)
            if not t:
                continue
            if t.startswith('ƒ') or t in SECTIONS or heading_name(q):
                break
            if is_label(t) or NUM_ROW.match(t) or FOOT.match(t):
                continue
            parts.append(t)
        out.append((owner, title, ' '.join(x for x in parts if x).strip()))
    return out


def mark(text, owner):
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
    occ = harvest(read_paras(args[0]))

    # какие особенности нужны нашим карточкам
    needed = {}
    for f in sorted(os.listdir(DATA)):
        if not f.endswith('.json') or f.startswith('_') or f in ('traits.json', 'schema.json'):
            continue
        card = json.load(open(os.path.join(DATA, f), encoding='utf-8'))
        for t in card.get('traits', []):
            title = (t.get('title') or t.get('name') or t.get('ref') or '').strip()
            if title:
                needed.setdefault(key_of(title), title.upper())

    lib, report = {}, []
    for k, title in sorted(needed.items()):
        hits = [o for o in occ if key_of(o[1]) == k]
        if not hits:
            report.append((title, 'НЕ НАЙДЕНА В КНИГЕ', ''))
            continue
        named = [o for o in hits if mark(o[2], o[0]) != o[2]]
        pool = named or hits
        owner, _, text = max(pool, key=lambda o: len(o[2]))
        text = mark(text, owner)
        lib[k] = {'title': title, 'text': text}
        report.append((title, '%d зн.' % len(text), text))

    if '--write' in sys.argv:
        json.dump({'_format': 'Особенности книги. {name} → название существа. '
                              'Из карточки: {"ref": "<ключ>"}.',
                   'traits': lib}, open(OUT, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=2)
        print('записано %d особенностей → %s\n' % (len(lib), OUT))
    for title, meta, text in report:
        print('■ %s  [%s]' % (title, meta))
        print('   %s' % text if text else '')
    return 0


if __name__ == '__main__':
    sys.exit(main())
