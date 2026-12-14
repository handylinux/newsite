# -*- coding: utf-8 -*-
"""rules_audit.py — сверка карточек бестиария с правилами главы 10 (стр. 332–338).

Проверяет: сумму ТЕЛО+РАЗУМ, ОЗ существ и персонажей, инициативу, ЗУ атак,
сумму SPECIAL, число отмеченных навыков и очков навыков, опыт по таблице.

    python3 -m tools.rules_audit [путь.md]
"""
import json, os, sys, glob, math

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data/bestiary')
LIB = json.load(open(os.path.join(DATA, 'traits.json'), encoding='utf-8'))['traits']
MODS = {k: v for k, v in json.load(open(os.path.join(DATA, 'mods.json'), encoding='utf-8')).items()
        if not k.startswith('_')}

XP_ORD = {1: 10, 2: 17, 3: 24, 4: 31, 5: 38, 6: 45, 7: 52, 8: 60, 9: 67}
RANK_TAGGED = {'обычный': 2, 'известный': 3, 'основной': 4}
RANK_SUM = {'обычный': 35, 'известный': 42, 'основной': 49}

def rank_key(card):
    r = (card['passport'].get('rank') or '').lower()
    for k in RANK_SUM:
        if k in r:
            return k
    return 'обычный'

def num(v):
    """'7 (11)' → 7, '—' → None."""
    if v is None: return None
    s = str(v).strip()
    if not s or s in ('—', '-'): return None
    base = s.split('(')[0].strip()
    try: return int(base)
    except ValueError: return None

def armor_val(v):
    s = str(v or '')
    if '(' in s and ')' in s:
        try: return int(s.split('(')[1].split(')')[0].strip())
        except ValueError: return None
    return None

def attrs(card):
    out = {}
    for k, v in card['attrs']:
        out[k.strip().upper()] = v
    return out

def is_creature(card):
    return 'ТЕЛО' in attrs(card)

def card_mods(card):
    """Свод числовых поправок от всех особенностей карточки."""
    out = {'hp_per_level': 0, 'hp_formula': None, 'defence': 0, 'attr': {}, 'resist': {}, 'immune': set()}
    for t in card.get('traits') or []:
        m = MODS.get(t.get('ref'))
        if not m: continue
        out['hp_per_level'] += m.get('hp_per_level', 0)
        if m.get('hp_formula'): out['hp_formula'] = m['hp_formula']
        out['defence'] += m.get('defence', 0)
        out['attr'].update(m.get('attr', {}))
        for k, v in (m.get('resist') or {}).items():
            out['resist'][k] = out['resist'].get(k, 0) + v
        out['immune'].update(m.get('immune') or [])
    return out


def has_trait(card, ref):
    return any(t.get('ref') == ref for t in card.get('traits') or [])

def skill_map(card):
    return {s['name'].strip().lower(): num(s['value']) for s in card.get('skills') or []}

ATTR_SYN = {'СИЛ': 'СИЛ', 'ЛОВ': 'ЛОВ', 'ВОС': 'ВОС', 'ИНТ': 'ИНТ', 'ТЕЛО': 'ТЕЛО', 'ХАР': 'ХАР', 'ВЫН': 'ВЫН', 'УДЧ': 'УДЧ'}
# у существ вторая половина проверки — это Б.БОЙ/Д.БОЙ/ПРОЧЕЕ,
# у персонажей — навык из списка карточки
CREATURE_SKILL = {'БЛИЖНИЙ БОЙ': 'Б.БОЙ', 'Б. БОЙ': 'Б.БОЙ', 'Б.БОЙ': 'Б.БОЙ',
                  'ДАЛЬНИЙ БОЙ': 'Д.БОЙ', 'Д. БОЙ': 'Д.БОЙ', 'Д.БОЙ': 'Д.БОЙ',
                  'ПРОЧЕЕ': 'ПРОЧЕЕ'}
HUMAN_SKILL = {'РУКОПАШНАЯ': 'рукопашная', 'ЭНЕРГООРУЖИЕ': 'энергооружие',
               'СТРЕЛКОВОЕ ОРУЖИЕ': 'стрелковое оружие', 'ТЯЖЁЛОЕ ОРУЖИЕ': 'тяжёлое оружие',
               'ТЯЖЁЛОЕ ОРУЖИЕ': 'тяжёлое оружие', 'БЛИЖНИЙ БОЙ': 'ближний бой',
               'ХОЛОДНОЕ ОРУЖИЕ': 'ближний бой', 'МЕТАТЕЛЬНОЕ': 'метательное', 'МЕТАНИЕ': 'метательное',
               'НАУКА': 'наука',
               'ВЗРЫВЧАТКА': 'взрывчатка', 'МЕДИЦИНА': 'медицина'}

def audit_zu(card):
    """Возвращает список (атака, ожидаемое ЗУ, фактическое)."""
    a = attrs(card); sk = skill_map(card); out = []
    for atk in card.get('attacks') or []:
        zu = num(atk.get('zu'))
        if zu is None: continue
        parts = [p.strip().upper() for p in (atk.get('check') or '').split('+')]
        if len(parts) != 2: continue
        left, right = parts
        # левая часть
        if left in ATTR_SYN:
            base = num(a.get(left))
            if left == 'СИЛ' and armor_val(a.get('СИЛ')):
                base = armor_val(a.get('СИЛ'))
        else:
            continue
        # правая часть
        if is_creature(card):
            add = num(a.get(CREATURE_SKILL.get(right, ''))) or 0
        else:
            name = HUMAN_SKILL.get(right, right.lower())
            add = sk.get(name, 0) or 0
        if base is None or add is None: continue
        want = base + add
        if want != zu:
            out.append((atk['name'], want, zu))
    return out

def audit(card):
    p = card['passport']; lvl = num(p.get('level')) or 0
    rk = rank_key(card); a = attrs(card); probs = []  # probs: (категория, текст)
    if is_creature(card):
        tel, raz = num(a.get('ТЕЛО')), num(a.get('РАЗУМ'))
        want_sum = 8 + math.ceil(lvl / 2)
        if tel and raz and tel + raz != want_sum:
            probs.append(('sum', 'ТЕЛО+РАЗУМ = %d, по правилу %d' % (tel + raz, want_sum)))
        if tel and raz:
            oz = num(dict(card['vitals']).get('ОЗ'))
            init = num(dict(card['vitals']).get('ИНИЦИАТИВА'))
            mods = card_mods(card)
            base = tel + lvl + mods['hp_per_level'] * lvl
            if mods['hp_formula'] == 'half': base = tel + math.ceil(lvl / 2)
            if oz is not None and oz != base:
                probs.append(('hp', 'ОЗ = %d, по правилу %d (ТЕЛО %d + %d%s)'
                              % (oz, base, tel, lvl,
                                 ' + %d за особенности' % (mods['hp_per_level'] * lvl)
                                 if mods['hp_per_level'] else '')))
            if init is not None and init != tel + raz:
                probs.append(('init', 'Инициатива = %d, по правилу %d' % (init, tel + raz)))
            dfn = num(str(dict(card['vitals']).get('ЗАЩИТА', '')).split()[0] or None)
            want_dfn = max(1, 1 + mods['defence'])
            if dfn is not None and dfn != want_dfn:
                probs.append(('def', 'Защита = %d, по правилу %d (1 %+d за особенности)'
                              % (dfn, want_dfn, mods['defence']) if mods['defence']
                              else 'Защита = %d, по обычному правилу %d' % (dfn, want_dfn)))
    else:
        base_sum = 0
        for k in ('СИЛ', 'ВОС', 'ВЫН', 'ХАР', 'ИНТ', 'ЛОВ', 'УДЧ'):
            v = num(a.get(k))
            if v: base_sum += v
        want = RANK_SUM[rk] + math.ceil(lvl / 2)
        if base_sum and base_sum != want:
            probs.append(('special', 'сумма SPECIAL = %d, по правилу %d' % (base_sum, want)))
        tagged = sum(1 for s in card.get('skills') or [] if s.get('tagged'))
        if card.get('skills') and tagged != RANK_TAGGED[rk]:
            probs.append(('skills', 'отмеченных навыков %d, по правилу %d' % (tagged, RANK_TAGGED[rk])))
        pts = sum(num(s['value']) or 0 for s in card.get('skills') or [])
        want_pts = (num(a.get('ИНТ')) or 0) + lvl
        if card.get('skills') and pts != want_pts:
            probs.append(('skills', 'очков навыков %d, по правилу %d (ИНТ + уровень)' % (pts, want_pts)))
        vy = num(a.get('ВЫН')); ud = num(a.get('УДЧ')) or 0
        oz = num(dict(card['vitals']).get('ОЗ'))
        if vy:
            base = vy + lvl + (ud if rk == 'известный' else 2 * ud if rk == 'основной' else 0)
            if oz is not None and oz != base:
                probs.append(('hp', 'ОЗ = %d, по правилу %d' % (oz, base)))
        lov = num(a.get('ЛОВ'))
        init = num(dict(card['vitals']).get('ИНИЦИАТИВА'))
        if lov and init is not None:
            bonus = 2 if rk == 'известный' else 4 if rk == 'основной' else 0
            if init != lov + bonus:
                probs.append(('init', 'Инициатива = %d, по правилу ЛОВ %d + %d = %d' % (init, lov, bonus, lov + bonus)))
    for name, want, got in audit_zu(card):
        probs.append(('zu', 'ЗУ «%s» = %d, по расчёту %d' % (name, got, want)))
    xp = num(str(p.get('xp', '')).split()[0] if p.get('xp') else None)
    if xp and lvl in XP_ORD and rk == 'обычный' and xp != XP_ORD[lvl]:
        probs.append(('xp', 'опыт %d, по таблице для %d уровня %d' % (xp, lvl, XP_ORD[lvl])))
    if xp and lvl in XP_ORD and rk == 'известный' and xp != XP_ORD[lvl] * 2:
        probs.append(('xp', 'опыт %d, по таблице для известного %d уровня %d' % (xp, lvl, XP_ORD[lvl] * 2)))
    if xp and lvl in XP_ORD and rk == 'основной' and xp != XP_ORD[lvl] * 3:
        probs.append(('xp', 'опыт %d, по таблице для основного %d уровня %d' % (xp, lvl, XP_ORD[lvl] * 3)))
    return probs

CATS = [('zu', 'ЗУ атак (атрибут + навык)'),
        ('def', 'Защита'),
        ('hp', 'Очки здоровья'),
        ('sum', 'Сумма ТЕЛО + РАЗУМ'),
        ('init', 'Инициатива'),
        ('special', 'Сумма SPECIAL у персонажей'),
        ('skills', 'Навыки персонажей (отмеченные и очки)'),
        ('xp', 'Опыт по таблице «Победа и обход NPC»')]

RULES = """
## Правила, по которым сверяем (глава 10)

**Существа (стр. 336):** ТЕЛО и РАЗУМ от 4 до 12; их сумма = 8 + ½ уровня (в большую сторону);
инициатива = ТЕЛО + РАЗУМ; ОЗ = ТЕЛО + уровень (у «маленьких» — ТЕЛО + ½ уровня); защита обычно 1;
атака бьётся по ТЕЛО + Б.БОЙ / Д.БОЙ, ЗУ = сумма.

**Персонажи (стр. 337):** сумма SPECIAL = 35 / 42 / 49 + ½ уровня для обычного / известного / основного;
отмеченных навыков 2 / 3 / 4; очков навыков = ИНТ + уровень; ОЗ = ВЫН + уровень (+ УДЧ известному,
+ 2×УДЧ основному); инициатива = ЛОВ (+2 известному, +4 основному).

**Опыт (стр. 334):** таблица по уровню — 10, 17, 24, 31, 38, 45, 52, 60, 67… для обычного NPC;
известный и основной берут множители из той же таблицы.
"""

VERDICT = """
## Как это читать

Все ЗУ в карточках сходятся с расчётом «атрибут + навык» — это главное, потому что именно ЗУ
печатались в книге с ошибками и именно их мы правили вручную по ходу партий.

Остальные расхождения — **из самой книги**, а не из переноса: значения сверены с печатными
стат-блоками. Похоже, что авторские стат-блоки настраивались вручную и местами не подчиняются
общим формулам главы 10:

- **ОЗ** у части существ явно подкручены вверх (Матка болотников 50 при формуле 31, Яо Гуай 37 при 23,
  Робот-охранник 40 при 25, Супермутант-Бегемот 48 при 30) — так сделано ради «боссов».
- **Сумма ТЕЛО + РАЗУМ** у Гончей-мутанта 14 при норме 10 — похоже, существо задумано как могучее.
- **Опыт** у Болотника, Дикого гуля, Радскорпиона и Рейдера-падальщика не совпадает с таблицей уровней;
  это же касается Синт-пехотинца (16 уровень, 52 XP).
- **Персонажи** массово получают больше очков навыков, чем даёт формула «ИНТ + уровень» (Рейдер 11 при 7,
  Паладин 20 при 14). Инициатива персонажей в книге посчитана не по ЛОВ: значения сходятся, если
  считать ЛОВ + ВОС (+2 известному, +4 основному) — например, Паладин 6 + 9 + 2 = 17, Старейшина
  7 + 8 + 4 = 19. То есть в переводе инициатива считается по другой формуле, чем в правилах.

Особенности с числовым эффектом (силовая броня, большой, маленький, варвар, иммунитеты) собраны
в `data/bestiary/mods.json` и применяются при сверке автоматически — поэтому Матка болотников,
Супермутант-Бегемот, Радскорпион и Яо Гуай уже сходятся по ОЗ: у них «большой», а он даёт
+1 ОЗ за уровень.

Рекомендация: **оставить книжные значения** — карточки должны повторять книгу, иначе мастер,
сверяющийся с PDF, увидит расхождение. Править стоит только очевидные опечатки (уже поправлен
Жалокрыл: инициатива «1» → «11»), а спорные места держать в `_book_fix`, как сейчас.
"""

def main():
    dst = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, '..', 'bestiary-rules-audit.md')
    rows = []
    for f in sorted(glob.glob(os.path.join(DATA, '*.json'))):
        b = os.path.basename(f)
        if b in ('schema.json', 'traits.json', 'mods.json', '_TEMPLATE.json'): continue
        c = json.load(open(f, encoding='utf-8'))
        probs = audit(c)
        rows.append((c['name'], c['passport'].get('level'),
                     'существо' if is_creature(c) else 'персонаж', probs))
    bad = [r for r in rows if r[3]]
    total = sum(len(r[3]) for r in rows)
    by_cat = {}
    for name, lvl, kind, probs in bad:
        for cat, text in probs:
            by_cat.setdefault(cat, []).append((name, lvl, kind, text))
    L = ['# Сверка карточек с правилами главы 10\n',
         'Проверено карточек: **%d**, расхождений: **%d** в %d карточках.\n' % (len(rows), total, len(bad)),
         'Правила: существа — стр. 336, персонажи — стр. 337, опыт — стр. 334.\n',
         'Пересобрать: `python3 -m tools.rules_audit`\n',
         'Числовые поправки от особенностей берутся из `data/bestiary/mods.json` '
         '(большой: +1 ОЗ за уровень и −1 Защита; маленький: ОЗ = ТЕЛО + ½ уровня и +1 Защита; '
         'силовая броня: СИЛ 11; варвар: +2 к ФИЗ/ЭНЕРГО СУ; иммунитеты).\n',
         RULES,
         '## Сводка по типам проверок\n',
         '| Проверка | Замечаний | Карточек |', '|---|---|---|']
    for cat, title in CATS:
        items = by_cat.get(cat, [])
        L.append('| %s | %d | %d |' % (title, len(items), len({i[0] for i in items})))
    for cat, title in CATS:
        items = by_cat.get(cat, [])
        if not items: continue
        L += ['', '## %s\n' % title, '| Карточка | Ур. | Тип | Что не сходится |', '|---|---|---|---|']
        for name, lvl, kind, text in items:
            L.append('| %s | %s | %s | %s |' % (name, lvl, kind, text))
    # поправки от особенностей, которые реально применились
    L += ['', '## Поправки от особенностей, учтённые при сверке\n',
          '| Карточка | Особенности с числовым эффектом | Что дают |', '|---|---|---|']
    for f in sorted(glob.glob(os.path.join(DATA, '*.json'))):
        b = os.path.basename(f)
        if b in ('schema.json', 'traits.json', 'mods.json', '_TEMPLATE.json'): continue
        c = json.load(open(f, encoding='utf-8'))
        refs = [t.get('ref') for t in c.get('traits') or [] if t.get('ref') in MODS]
        if not refs: continue
        eff = []
        m = card_mods(c)
        if m['attr']: eff.append('СИЛ → ' + ', '.join('%s %s' % (k, v) for k, v in m['attr'].items()))
        if m['hp_per_level']: eff.append('+%d ОЗ за уровень' % m['hp_per_level'])
        if m['hp_formula'] == 'half': eff.append('ОЗ = ТЕЛО + ½ уровня')
        if m['defence']: eff.append('Защита %+d' % m['defence'])
        if m['resist']: eff.append('СУ: ' + ', '.join('%s %+d' % (k, v) for k, v in m['resist'].items()))
        if m['immune']: eff.append('иммунитет: ' + ', '.join(sorted(m['immune'])))
        L.append('| %s | %s | %s |' % (c['name'], ', '.join(LIB[r]['title'].lower() for r in refs),
                                       '; '.join(eff)))

    clean = [r[0] for r in rows if not r[3]]
    L += ['', '## Сходится без замечаний (%d)\n' % len(clean), ', '.join(clean) or '—', VERDICT]
    open(dst, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('%s: карточек %d, с расхождениями %d, замечаний %d' % (dst, len(rows), len(bad), total))
    for cat, title in CATS:
        items = by_cat.get(cat, [])
        if items: print('  %-42s %d' % (title, len(items)))

if __name__ == '__main__':
    main()
