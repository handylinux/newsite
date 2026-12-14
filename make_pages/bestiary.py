# -*- coding: utf-8 -*-
"""bestiary.py — карточка существа по утверждённому шаблону.

Модель: одна статья = одно существо. Данные — data/bestiary/<alias>.json
(получены tools/bestiary_extract.py), библиотека особенностей —
data/bestiary/traits.json с подстановкой {name}/{alias}.

Раскладка: ряд 6+6 (картинка | лист характеристик), ряд 12 (лор).
Лист: атрибуты → навыки → ОЗ/инициатива/защита → переносимый вес/бонус/удача
→ сопротивления (+прочее) → атаки → особенности → добыча.
Между ячейками границ нет, тон чередуется; у чёрных шапок — белые волоски.

  python3 -m make_pages.bestiary --build        # out/bestiary/*.html
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data/bestiary')
OUT = os.path.join(ROOT, 'out/bestiary')


def esc(text):
    return (str(text).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))


DISPLAY_EXCEPTIONS = {'Яо гуай': 'Яо Гуай',
                      'Мистер помощник': 'Мистер Помощник',
                      'Мистер храбрец': 'Мистер Храбрец',
                      'Пулеметная турель mk i': 'Пулеметная турель MK I',
                      'Пулеметная турель mk iii': 'Пулеметная турель MK III',
                      'Пулеметная турель mk v': 'Пулеметная турель MK V'}
GENITIVE_EXCEPTIONS = {'Яо Гуай': 'Яо Гуая',
                       'Мистер Помощник': 'Мистера Помощника',
                       'Мистер Храбрец': 'Мистера Храбреца',
                       'Писец': 'Писца',
                       'Гончая-мутант': 'Гончей-мутанта',
                       'Супермутант-бестия': 'Супермутанта-бестии',
                       'Пулеметная турель MK I': 'Пулеметной турели MK I',
                       'Пулеметная турель MK III': 'Пулеметной турели MK III',
                       'Пулеметная турель MK V': 'Пулеметной турели MK V',
                       'Пулеметная турель (настенная)': 'Пулеметной турели (настенной)',
                       '3-х зарядная пулеметная турель (настенная)':
                           '3-х зарядной пулеметной турели (настенной)',
                       'Лазерная турель (настенная)': 'Лазерной турели (настенной)',
                       '3-х зарядная лазерная турель (настенная)':
                           '3-х зарядной лазерной турели (настенной)'}


def display_name(card):
    """Название для текста: «КОГОТЬ СМЕРТИ» → «Коготь смерти»."""
    name = card['name']
    if not name.isupper():
        return name
    parts = name.split()
    out = [parts[0][:1] + parts[0][1:].lower()]
    out += [w.lower() for w in parts[1:]]
    shown = ' '.join(out)
    return DISPLAY_EXCEPTIONS.get(shown, shown)


ADJECTIVE_ENDINGS = ('ийся', 'ый', 'ий', 'ая', 'яя', 'ое', 'ее')


def _is_adjective(word):
    return word.lower().endswith(ADJECTIVE_ENDINGS)


def decline_word(word):
    """Одно слово в родительный падеж (с сохранением регистра)."""
    low = word.lower()
    up = word[-1:].isupper()

    def add(ch):
        return ch.upper() if up else ch

    if low.endswith('ь'):
        stem = word[:-1]
        if stem[-2:].lower() in ('от', 'ет', 'ен', 'ор', 'ол'):
            stem = stem[:-2] + stem[-1]          # коготь → когтя, дутень → дутня
        return stem + add('я')
    if low.endswith('ийся') or low.endswith(('ый', 'ий')):
        tail_sya = low.endswith('ийся')
        stem = word[:-4] if tail_sya else word[:-2]
        soft = stem[-1:].lower() in 'жшщчц'
        out = stem + (('ЕГО' if up else 'его') if soft else ('ОГО' if up else 'ого'))
        return out + 'ся' if tail_sya else out       # дикий → дикого, светящийся → светящегося
    if low.endswith(('а', 'я')):
        return word[:-1] + add('и' if low[-2:-1] in 'гкхжшщч' else 'ы')
    if low.endswith(('й', 'о', 'е')):
        return word[:-1] + add('я')
    return word + add('а')


def genitive(name):
    """Родительный падеж названия: «Коготь смерти» → «Когтя смерти», «Дикий гуль» → «Дикого гуля».

    Склоняется главное слово: если первое слово — прилагательное, то и существительное
    после него. Составные названия через дефис склоняются по частям.
    """
    if name in GENITIVE_EXCEPTIONS:
        return GENITIVE_EXCEPTIONS[name]
    words = name.split()
    if not words:
        return name
    if _is_adjective(words[0]) and len(words) > 1:
        words[0] = decline_word(words[0])
        words[1] = decline_word(words[1])
    else:
        words[0] = '-'.join(decline_word(part) for part in words[0].split('-'))
    return ' '.join(words)


def substitute(text, card):
    shown = display_name(card)
    for key, value in (('{name_gent}', genitive(shown)),
                       ('{name}', shown),
                       ('{alias}', card['alias'])):
        text = text.replace(key, value)
    # Existing trait-library entries use the textual abbreviation; publish the
    # Joomla token instead so it renders as the combat die icon.
    return re.sub(r'(\d+)\s*КД(?![А-Яа-яЁё])', r'\1 {/CD}', text)


def load_library():
    try:
        with open(os.path.join(DATA, 'traits.json'), encoding='utf-8') as f:
            return json.load(f)['traits']
    except (OSError, ValueError, KeyError):
        return {}


LIBRARY = load_library()

# Joomla replaces this token with the combat die icon.
CD = '{/CD} '


# ── ячейки ───────────────────────────────────────────────────────────────────
def cell(text, cls=''):
    return '<div class="bst-c %s">%s</div>' % (cls, text)


def th(label):
    return '<div class="bst-c bst-th">%s</div>' % esc(label)


def bar(text):
    return '<div class="bst-c bst-bar">%s</div>' % esc(text)


def sec(n, inner, cls=''):
    return ('<div class="bst-sec %s" style="--n:%d">%s</div>' % (cls, n, inner))


def sec_cols(cols, inner, cls=''):
    return ('<div class="bst-sec %s" style="--cols:%s">%s</div>' % (cls, cols, inner))


def render_value(value, index):
    """Значение ячейки: строка, число или список локаций [{v, loc}]."""
    z = 'bst-z-a' if index % 2 == 0 else 'bst-z-b'
    if isinstance(value, list):
        body = ''.join('<span class="bst-line">%s%s</span>'
                       % (esc(x['v']), (' <i>(%s)</i>' % esc(x['loc'])) if x.get('loc') else '')
                       for x in value)
        return cell(body, 'bst-v bst-v-multi %s' % z)
    val = esc(value)
    shrink = ' bst-v-sm' if (' ' not in val and len(val) > 6) else ''
    return cell(val, 'bst-v %s%s' % (z, shrink))


def pairs_section(pairs, extra_cls=''):
    """Пара «заголовок — значение» одной сеткой.

    Колонки — `auto`, а не равные доли: длинные заголовки («ПЕРЕНОСИМЫЙ ВЕС»,
    «БОНУС Б.БОЯ») забирают столько места, сколько им нужно, а остаток делится
    поровну. С равными долями такие заголовки не влезали в ячейку."""
    labels = ''.join(th(p[0]) for p in pairs)
    values = ''.join(render_value(p[1], i) for i, p in enumerate(pairs))
    return sec_cols('repeat(%d, auto)' % len(pairs), labels + values, extra_cls)


# ── секции листа ─────────────────────────────────────────────────────────────
def s_attrs(c):
    return pairs_section(c['attrs']) if c.get('attrs') else ''


def s_skills(c):
    skills = c.get('skills') or []
    if not skills:
        return ''
    rows = [bar('Навыки')]
    for i, sk in enumerate(skills):
        z = 'bst-z-a' if (i // 2) % 2 == 0 else 'bst-z-b'
        star = '<i class="bst-star">■</i>' if sk.get('tagged') else ''
        rows.append(cell('%s%s' % (esc(sk['name']), star), '%s bst-sk-n' % z))
        rows.append(cell(esc(sk['value']), 'bst-v %s bst-sk-v' % z))
    note = cell('<i class="bst-star">■</i>&nbsp;отмеченный навык', 'bst-note bst-sk-note')
    if len(skills) % 2:
        rows.append(note)
    else:
        rows.append(cell('', 'bst-pad bst-pad-wide'))
        rows.append(note)
    return sec_cols('minmax(0,1fr) 38px minmax(0,1fr) 38px', ''.join(rows), 'bst-sec--skills')


def s_vitals(c):
    return pairs_section(c['vitals']) if c.get('vitals') else ''


def s_extra(c):
    return pairs_section(c['extra']) if c.get('extra') else ''


def s_resist(c):
    if not c.get('resist'):
        return ''
    return pairs_section(c['resist'])


def s_attacks(c):
    attacks = c.get('attacks') or []
    if not attacks:
        return ''
    rows = [bar('Атаки')]
    for i, a in enumerate(attacks):
        zu = (' <b class="bst-zu">ЗУ %s</b>' % esc(a['zu'])) if a.get('zu') else ''
        tags = (', <span class="bst-tags">%s</span>'
                % ', '.join(esc(t).replace(' ', '&nbsp;') for t in a['tags'])) if a.get('tags') else ''
        dmg = ('<b>%s</b> ' % esc(a['dmg'])) if a.get('dmg') else ''
        rows.append(cell(
            '<span class="bst-a-name"><span class="bst-b"></span>%s%s%s</span>'
            '<span class="bst-a-dmg">%s%s%s%s</span>'
            % (esc(a['name']), (': ' + esc(a['check'])) if a.get('check') else '', zu, dmg, CD, esc(a['type']), tags),
            'bst-z-%s' % ('a' if i % 2 == 0 else 'b')))
    return sec(1, ''.join(rows))


def trait_resolve(t, c):
    if t.get('ref'):
        entry = LIBRARY.get(t['ref'], {})
        title = t.get('title') or entry.get('title', t['ref'])
        text = t.get('text') or entry.get('text', '')
    else:
        title, text = t.get('name', ''), t.get('text', '')
    return title, substitute(text, c)


def s_traits(c):
    traits = c.get('traits') or []
    if not traits:
        return ''
    rows = [bar('Особенности')]
    for i, t in enumerate(traits):
        title, text = trait_resolve(t, c)
        inner = ('<b>%s:</b> %s' % (esc(title), text)) if text else ('<b>%s</b>' % esc(title))
        rows.append(cell('<span class="bst-b"></span>' + inner,
                         'bst-z-%s' % ('a' if i % 2 == 0 else 'b')))
    return sec(1, ''.join(rows))


def s_loot(c):
    if not (c.get('loot') or '').strip():
        return ''
    return sec(1, bar('Добыча') + cell(c['loot'], 'bst-z-a'))


def sheet(c):
    return ('<div class="bst-sheet">%s</div>'
            % ''.join([s_attrs(c), s_skills(c), s_vitals(c), s_extra(c),
                       s_resist(c), s_attacks(c), s_traits(c), s_loot(c)]))


def passport_line(c):
    p = c.get('passport') or {}
    parts = ['Уровень %s' % p['level'] if p.get('level') else '',
             p.get('type', ''), p.get('rank', ''), p.get('xp', '')]
    return ' · '.join(x for x in parts if x and x not in ('?', '—'))


def render(c):
    """Фрагмент для introtext: ряд 6+6 и ряд 12."""
    img = c.get('img') or ''
    hero = ('<div class="hero-img"><img alt="%s" src="%s" loading="lazy" decoding="async"></div>'
            % (esc(c['name']), esc(img))) if img \
        else '<div class="bst-hero-empty" aria-hidden="true"></div>'
    lore = ('<p class="descr">%s</p>' % c['lore']) if (c.get('lore') or '').strip() else ''
    return (
        '<div class="catalog bst"><div class="container">\n'
        '  <div class="row"><div class="col-12">'
        '<h2 id="own-title" class="page-title">%s</h2>'
        '<p class="bst-passport">%s</p></div></div>\n'
        '  <div class="row">\n'
        '    <div class="col-12 col-lg-6 bst-hero">%s</div>\n'
        '    <div class="col-12 col-lg-6 bst-sheet-col">%s</div>\n'
        '  </div>\n'
        '  <div class="row"><div class="col-12 bst-lore">%s</div></div>\n'
        '</div></div>\n'
        % (esc(c['name']), esc(passport_line(c)), hero, sheet(c), lore))


# ── партия: приём большого массива данных от заполняющего агента ────────────
PASSPORT_KEYS = ('level', 'type', 'rank')


def normalize(card):
    """Приводим значения к тому виду, который ждёт вёрстка."""
    c = dict(card)
    c['alias'] = str(c.get('alias', '')).strip()
    c['name'] = str(c.get('name', '')).strip()
    p = dict(c.get('passport') or {})
    if str(p.get('level', '')).isdigit():
        p['level'] = int(p['level'])
    xp = str(p.get('xp', '') or '').strip()
    if xp.isdigit():
        xp = '%s XP' % xp
    p['xp'] = xp
    c['passport'] = p
    for key in ('attrs', 'vitals', 'extra', 'resist'):
        rows = []
        for row in (c.get(key) or []):
            rows.append([str(row[0]), row[1] if isinstance(row[1], list) else str(row[1])])
        c[key] = rows
    c['skills'] = [{'name': str(s['name']), 'value': str(s['value']),
                    'tagged': bool(s.get('tagged'))} for s in (c.get('skills') or [])]
    attacks = []
    for a in (c.get('attacks') or []):
        attacks.append({'name': str(a['name']).strip(), 'check': str(a['check']).strip().upper(),
                        'zu': str(a.get('zu', '') or ''), 'dmg': str(a.get('dmg', '') or ''),
                        'type': str(a.get('type', '') or ''),
                        'tags': [str(t) for t in (a.get('tags') or [])]})
    c['attacks'] = attacks
    c['traits'] = list(c.get('traits') or [])
    c['loot'] = str(c.get('loot', '') or '')
    c['lore'] = str(c.get('lore', '') or '')
    c['img'] = str(c.get('img', '') or '')
    return c


def validate(c):
    """Возвращает список ошибок вёрстки/данных. Пустой список — карточка соберётся."""
    e = []
    if not re.match(r'^[a-z0-9][a-z0-9-]*$', c.get('alias', '')):
        e.append('alias: нужен слаг латиницей через дефис')
    if not c.get('name'):
        e.append('name: пусто')
    p = c.get('passport') or {}
    for k in PASSPORT_KEYS:
        if not p.get(k):
            e.append('passport.%s: пусто' % k)
    if p.get('rank') and p['rank'] not in ('Обычное существо', 'Могучее существо',
                                           'Легендарное существо', 'Обычный персонаж', 'Основной персонаж',
                                           'Известный персонаж'):
        e.append('passport.rank: «%s» вне книжного списка' % p['rank'])
    for key in ('attrs', 'vitals', 'extra', 'resist'):
        for row in c.get(key) or []:
            if not isinstance(row, list) or len(row) != 2:
                e.append('%s: нужна пара [подпись, значение], пришло %r' % (key, row))
    kinds = [row[0].upper() for row in (c.get('vitals') or [])]
    if kinds and kinds != ['ОЗ', 'ИНИЦИАТИВА', 'ЗАЩИТА'][:len(kinds)]:
        e.append('vitals: порядок должен быть ОЗ → ИНИЦИАТИВА → ЗАЩИТА, пришло %s' % kinds)
    for a in c.get('attacks') or []:
        if not a.get('name') or not a.get('check'):
            e.append('attack: нужны name и check (%r)' % a.get('name'))
    for t in c.get('traits') or []:
        if t.get('ref') and t['ref'] not in LIBRARY:
            e.append('trait.ref «%s» нет в библиотеке traits.json' % t['ref'])
        if not t.get('ref') and not t.get('name'):
            e.append('trait: нужен ref либо name')
    for key in ('loot', 'lore', 'attrs', 'vitals', 'attacks', 'traits', 'skills', 'name'):
        blob = json.dumps(c.get(key, ''), ensure_ascii=False)
        if re.search(r'<(?!/?a[ >]|/?b>|/?strong>|/?i>|/?span|/?br|/?p>|img )', blob):
            e.append('%s: HTML допустим только в loot/lore и только теги a,b,strong,i,span,br,p,img' % key)
    return e


def run_batch(path, check_only=False):
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    cards = data.get('creatures') or []
    if not cards:
        print('в файле нет массива creatures — нечего собирать')
        return 1
    os.makedirs(OUT, exist_ok=True)
    bad = 0
    for raw in cards:
        c = normalize(raw)
        errs = validate(c)
        if errs:
            bad += 1
            print('✗ %-24s %s' % (c.get('alias') or '?', '; '.join(errs)))
            continue
        print('✓ %-24s %-24s атрибутов=%d навыков=%d атак=%d особенностей=%d'
              % (c['alias'], c['name'], len(c['attrs']), len(c['skills']),
                 len(c['attacks']), len(c['traits'])))
        if check_only:
            continue
        with open(os.path.join(DATA, c['alias'] + '.json'), 'w', encoding='utf-8') as f:
            json.dump(c, f, ensure_ascii=False, indent=2)
        with open(os.path.join(OUT, c['alias'] + '.html'), 'w', encoding='utf-8') as f:
            f.write(render(c))
    print('\nкарточек: %d, с ошибками: %d, режим: %s'
          % (len(cards), bad, 'только проверка' if check_only else 'собрано'))
    return 1 if bad else 0


def publish_payload(path=None):
    """Собирает datacache/bestiary-publish.json: id статьи + готовый introtext."""
    dst = path or os.path.join(ROOT, 'datacache/bestiary-publish.json')
    items = []
    for name in sorted(os.listdir(DATA)):
        if name.startswith('_') or not name.endswith('.json') or name in ('traits.json', 'schema.json', 'mods.json'):
            continue
        with open(os.path.join(DATA, name), encoding='utf-8') as f:
            card = json.load(f)
        src = (card.get('_source') or {}).get('id')
        if not src:
            print('  пропуск (нет id статьи): %s' % card.get('alias'))
            continue
        html_path = os.path.join(OUT, name.replace('.json', '.html'))
        with open(html_path, encoding='utf-8') as f:
            html = f.read()
        items.append({'id': int(src), 'alias': card['alias'], 'introtext': html})
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, 'w', encoding='utf-8') as f:
        json.dump(items, f, ensure_ascii=False)
    print('%s: статей %d, %d КБ' % (dst, len(items), len(json.dumps(items, ensure_ascii=False)) // 1024))
    return 0


def main():
    args = sys.argv[1:]
    if '--publish-payload' in args:
        return publish_payload()
    if '--batch' in args:
        path = args[args.index('--batch') + 1]
        return run_batch(path, '--check' in args)
    os.makedirs(OUT, exist_ok=True)
    files = sorted(f for f in os.listdir(DATA)
                   if f.endswith('.json') and not f.startswith('_')
                   and f not in ('traits.json', 'schema.json', 'mods.json'))
    for name in files:
        with open(os.path.join(DATA, name), encoding='utf-8') as f:
            card = json.load(f)
        html = render(card)
        with open(os.path.join(OUT, name.replace('.json', '.html')), 'w', encoding='utf-8') as f:
            f.write(html)
        print('%-26s %5d байт' % (name.replace('.json', ''), len(html)))
    print('\nитого страниц: %d' % len(files))


if __name__ == '__main__':
    sys.exit(main())
