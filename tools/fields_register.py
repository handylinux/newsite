# -*- coding: utf-8 -*-
"""fields_register.py — реестр критериев фильтрации по карточкам бестиария.

Собирает из data/bestiary/*.json сводку: уровень, ранг, тип, XP, СУ, особенности,
атаки и типы урона. Атрибуты SPECIAL/РАЗУМ в реестр НЕ попадают (решение владельца).

    python3 -m tools.fields_register [путь.md]
"""
import json, os, sys, glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data/bestiary')
LIB = json.load(open(os.path.join(DATA, 'traits.json'), encoding='utf-8'))['traits']
MODS = {k: v for k, v in json.load(open(os.path.join(DATA, 'mods.json'), encoding='utf-8')).items()
        if not k.startswith('_')}


def mods_note(card):
    """Что особенность делает с числами — это и попадает в поля фильтров."""
    eff = []
    for t in card.get('traits') or []:
        m = MODS.get(t.get('ref'))
        if not m:
            continue
        if m.get('attr'):
            eff.append('; '.join('%s → %s' % (k, v) for k, v in m['attr'].items()))
        if m.get('hp_per_level'):
            eff.append('ОЗ +%d за уровень' % m['hp_per_level'])
        if m.get('hp_formula') == 'half':
            eff.append('ОЗ = ТЕЛО + ½ ур.')
        if m.get('defence'):
            eff.append('Защита %+d' % m['defence'])
        if m.get('resist'):
            eff.append('СУ: ' + ', '.join('%s %+d' % (k, v) for k, v in m['resist'].items()))
    return ', '.join(eff)

def trait_titles(card):
    out = []
    for t in card.get('traits') or []:
        if t.get('ref'):
            out.append(LIB.get(t['ref'], {}).get('title', t['ref']).capitalize() if False else LIB.get(t['ref'], {}).get('title', t['ref']))
        elif t.get('name'):
            out.append(t['name'])
    return out

def resist_val(card, key):
    for row in card.get('resist') or []:
        if row[0] == key:
            v = row[1]
            if isinstance(v, str):
                return v
            parts = []
            for it in v:
                val = (it.get('v') or '').lstrip('; ')
                loc = it.get('loc') or ''
                parts.append('%s (%s)' % (val, loc) if loc else val)
            return '; '.join(parts)
    return ''

def dmg_types(card):
    types = []
    for a in card.get('attacks') or []:
        t = (a.get('type') or '').strip()
        for w in ('Физический', 'Энергоурон', 'Радиоактивный', 'Взрыв'):
            if w.lower() in t.lower() and w not in types:
                types.append(w)
    return types

def main():
    dst = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, '..', 'bestiary-fields.md')
    cards = []
    for f in sorted(glob.glob(os.path.join(DATA, '*.json'))):
        b = os.path.basename(f)
        if b in ('schema.json', 'traits.json', 'mods.json', '_TEMPLATE.json'):
            continue
        c = json.load(open(f, encoding='utf-8'))
        cards.append(c)
    cards.sort(key=lambda c: (int(c['passport']['level']) if str(c['passport']['level']).isdigit() else 0, c['alias']))

    L = []
    L.append('# Бестиарий: критерии фильтрации и значения по карточкам\n')
    L.append('Реестр собран из `data/bestiary/*.json` (`python3 -m tools.fields_register`).')
    L.append('Атрибуты SPECIAL и РАЗУМ в фильтры **не идут** — решение владельца.\n')
    L.append('Всего карточек: **%d**.\n' % len(cards))

    L.append('## 1. Какие поля заводить (кастомные поля Joomla)\n')
    L.append('| Поле | Тип com_fields | Что кладём | Как фильтровать |')
    L.append('|---|---|---|---|')
    L.append('| `bst-level` | `number` (целое) | уровень существа | диапазон «от–до» |')
    L.append('| `bst-rank` | `list` | Обычное существо / Обычный персонаж / Основной персонаж / Известный персонаж | выбрать значение |')
    L.append('| `bst-type` | `list` | Робот, Мутировавший Человек, Животное… | выбрать значение |')
    L.append('| `bst-xp` | `number` | XP из паспорта | диапазон |')
    L.append('| `bst-su-phys` ….`bst-su-poison` | `number` ×4 | ФИЗ / ЭНЕРГО / РАД / ЯД; «Иммунитет» = **999**, по локациям берём минимум | «сопротивление ≥ N», «иммунитет = да» |')
    L.append('| `bst-dmg` | `list` (несколько значений через повтор поля) | типы урона из атак | выбрать тип |')
    L.append('| `bst-range` | `list` | Ближний бой / Дистанция Ср / Дистанция Дл. / Только бомба | выбрать |')
    L.append('| `bst-trait` | `list` (по ключам библиотеки) | особенности из `traits.json` | выбрать особенность |')
    L.append('| `bst-attack` | `list` (по именам атак) | ЛАЗЕР ИНСТИТУТА, ДРЫН, ПУЛЕМЕТ… | выбрать атаку |')
    L.append('')
    L.append('Особенности и атаки удобнее держать **списком с множественным выбором** (или Joomla-тегами):')
    L.append('фильтр по «есть особенность X» и «есть атака Y» — самые частые запросы мастера.\n')
    L.append('## 2. Сводка по карточкам\n')
    L.append('| Карточка | Ур. | XP | Ранг | Тип | ФИЗ / ЭНЕРГО / РАД / ЯД | Особенности | Атаки (ЗУ/урон) | Типы урона | Поправки от особенностей |')
    L.append('|---|---|---|---|---|---|---|---|---|---|')
    for c in cards:
        p = c['passport']
        tr = trait_titles(c)
        at = ['%s %s/%s' % (a['name'].title(), a.get('zu') or '—', a.get('dmg') or '—') for a in c.get('attacks') or []]
        L.append('| %s | %s | %s | %s | %s | %s / %s / %s / %s | %d: %s | %d: %s | %s | %s |' % (
            c['name'], p['level'], p.get('xp', ''), p.get('rank', ''), p.get('type', ''),
            resist_val(c, 'ФИЗ. СУ'), resist_val(c, 'ЭНЕРГО. СУ'), resist_val(c, 'РАД. СУ'), resist_val(c, 'ЯД СУ'),
            len(tr), ', '.join(x.lower() for x in tr) or '—',
            len(at), '; '.join(at) or '—',
            ', '.join(dmg_types(c)) or '—',
            mods_note(c) or '—'))
    L.append('')
    L.append('## 3. Что важно помнить при заливке полей\n')
    L.append('- «Иммунитет» в СУ — не число: храним как **999** (и отдельным `list`-полем `bst-immune` = да/нет).')
    L.append('- СУ по локациям (голова/тело/руки/ноги) в фильтр берём **по минимуму**; полная раскладка остаётся в карточке.')
    L.append('- У атак без проверки (бомба камикадзе) ЗУ пустое — в реестре стоит «—».')
    L.append('- SPECIAL / РАЗУМ / навыки сознательно не выносим: фильтровать по ним никто не просил.')
    L.append('- **В поля кладём эффективные значения**: у Паладина СИЛ в фильтре — **11** (силовая броня), '
             'а не напечатанные 7; у «больших» в ОЗ уже сидит +1 за уровень, у «маленьких» ОЗ идёт по '
             'формуле ТЕЛО + ½ уровня. Источник поправок — `data/bestiary/mods.json`.')
    text = '\n'.join(L) + '\n'
    open(dst, 'w', encoding='utf-8').write(text)
    print('%s: карточек %d, %d КБ' % (dst, len(cards), len(text.encode('utf-8')) // 1024))

if __name__ == '__main__':
    main()
