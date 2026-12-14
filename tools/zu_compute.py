# -*- coding: utf-8 -*-
"""zu_compute.py — ЗУ = сумма того, что заявлено в проверке атаки.

Правило владельца: ЗУ не «считывается» с печатной страницы, а считается по
атрибутам и навыку, которые указаны в самой атаке (в книге есть опечатки).
  ТЕЛО 9 + Б.БОЙ 5  → ЗУ 14
  СИЛ 8 + Рукопашная 2 → ЗУ 10
Прочерк «—» считается нулём. Если навык или атрибут не найден, ЗУ не трогаем и
пишем замечание.

  python3 -m tools.zu_compute            — только отчёт
  python3 -m tools.zu_compute --apply    — записать ЗУ в data/bestiary/*.json
"""
import json
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data/bestiary')

SKILL_ALIASES = {
    'РУКОПАШНАЯ': 'РУКОПАШНАЯ', 'РУКОПАШНЯ': 'РУКОПАШНАЯ',
    'БЛИЖНИЙ БОЙ': 'БЛИЖНИЙ БОЙ',
    'СТРЕЛКОВОЕ ОРУЖИЕ': 'СТРЕЛКОВОЕ ОРУЖИЕ',
    'МЕТАНИЕ': 'МЕТАТЕЛЬНОЕ', 'МЕТАТЕЛЬНОЕ': 'МЕТАТЕЛЬНОЕ',
    'ВЗРЫВЧАТКА': 'ВЗРЫВЧАТКА',
    'ТЯЖЕЛОЕ ОРУЖИЕ': 'ТЯЖЕЛОЕ ОРУЖИЕ',
    'ЭНЕРГООРУЖИЕ': 'ЭНЕРГООРУЖИЕ',
    'АТЛЕТИКА': 'АТЛЕТИКА', 'ВЫЖИВАНИЕ': 'ВЫЖИВАНИЕ', 'МЕДИЦИНА': 'МЕДИЦИНА',
    'РЕМОНТ': 'РЕМОНТ', 'СКРЫТНОСТЬ': 'СКРЫТНОСТЬ', 'КРАСНОРЕЧИЕ': 'КРАСНОРЕЧИЕ',
}
ATTR_ALIASES = {
    'Б.БОЙ': 'Б.БОЙ', 'Б. БОЙ': 'Б.БОЙ', 'БЛИЖНИЙ БОЙ': 'Б.БОЙ',
    'Д.БОЙ': 'Д.БОЙ', 'Д. БОЙ': 'Д.БОЙ', 'ДАЛЬНИЙ БОЙ': 'Д.БОЙ',
    'ТЕЛО': 'ТЕЛО', 'РАЗУМ': 'РАЗУМ', 'ПРОЧЕЕ': 'ПРОЧЕЕ',
    'СИЛ': 'СИЛ', 'ВОС': 'ВОС', 'ВЫН': 'ВЫН', 'ХАР': 'ХАР',
    'ИНТ': 'ИНТ', 'ЛОВ': 'ЛОВ', 'УДЧ': 'УДЧ',
}


def norm(s):
    s = str(s or '').upper().replace('Ё', 'Е')
    return re.sub(r'\s+', ' ', s).strip()


def num(v):
    v = norm(v)
    if v in ('—', '–', '-', ''):
        return 0
    return int(v) if v.isdigit() else None


def maps(card):
    attrs = {norm(k): num(v) for k, v in card.get('attrs', [])}
    skills = {}
    for s in card.get('skills', []):
        key = SKILL_ALIASES.get(norm(s['name']), norm(s['name']))
        skills[key] = num(s['value'])
    return attrs, skills


def compute(card, attack):
    """Возвращает (значение, пояснение) или (None, причина)."""
    attrs, skills = maps(card)
    check = norm(attack.get('check', '')).replace('+', ' + ')
    parts = [p.strip() for p in re.split(r'\+', check) if p.strip()]
    if len(parts) != 2:
        return None, 'проверка не разобрана: %r' % attack.get('check')
    total, used = 0, []
    for part in parts:
        akey = ATTR_ALIASES.get(part)
        if akey and akey in attrs and attrs[akey] is not None:
            total += attrs[akey]
            used.append('%s %s' % (akey, attrs[akey]))
        else:
            key = SKILL_ALIASES.get(part, part)
            if key not in skills or skills[key] is None:
                return None, 'нет навыка %s' % part
            total += skills[key]
            used.append('%s %s' % (part, skills[key]))
    return total, ' + '.join(used)


def main():
    apply_ = '--apply' in sys.argv
    files = sorted(f for f in os.listdir(DATA)
                   if f.endswith('.json') and not f.startswith('_')
                   and f not in ('traits.json', 'schema.json'))
    rows, changed = [], 0
    for name in files:
        path = os.path.join(DATA, name)
        card = json.load(open(path, encoding='utf-8'))
        touched = False
        for a in card.get('attacks', []):
            value, note = compute(card, a)
            if value is None:
                rows.append((card['alias'], a['name'], a.get('zu') or '—', '—', note))
                continue
            printed = a.get('zu') or ''
            if str(value) != printed:
                rows.append((card['alias'], a['name'], printed or '—', str(value), note))
                if apply_:
                    a.setdefault('_zu_book', printed or None)
                    a['zu'] = str(value)
                    touched = True
                    changed += 1
            elif apply_ and a.get('_zu_book'):
                a.pop('_zu_book', None)
                touched = True
        if touched and apply_:
            json.dump(card, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

    print('%-22s %-28s %-6s %-6s %s' % ('существо', 'атака', 'было', 'стало', 'пояснение'))
    for r in rows:
        print('%-22s %-28s %-6s %-6s %s' % r)
    print('\nрасхождений: %d%s' % (len(rows), ', записано: %d' % changed if apply_ else ' (отчёт)'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
