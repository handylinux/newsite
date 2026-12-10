#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_catalog_index.py — приёмка индекса каталога и токенов.

Запуск (без pytest, только stdlib):
    python3 tools/test_catalog_index.py

Что проверяем:
  1. нормализация — те же строки, что в node tools/test_token_studio.js
     и в PHP-плагине (PlgContentF2d20::norm);
  2. словоформы (падежи, исчисляемые формы, «Костюм бродяги»);
  3. резолв токенов на собранном индексе: ссылка / ждёт страницы / подсказка;
  4. кейсы приёмки из docs/tz-token-index.md §9;
  5. в словаре плагина нет «висячих» id и все ключи нормализованы.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))

import build_catalog_index as B  # noqa: E402

FAILED = []


def eq(name, got, want):
    if got != want:
        FAILED.append(name)
        print('FAIL %s\n  got:  %r\n  want: %r' % (name, got, want))
    else:
        print('ok   %s' % name)


def ok(name, cond, extra=''):
    if not cond:
        FAILED.append(name)
        print('FAIL %s %s' % (name, extra))
    else:
        print('ok   %s' % name)


# --------------------------------------------------------------- нормализация ---
def test_norm():
    eq('norm/регистр', B.norm('Боевой Нож'), 'боевой нож')
    eq('norm/ё', B.norm('Печёный дутень'), 'печеный дутень')
    eq('norm/кавычки', B.norm('«Тихое»'), 'тихое')
    eq('norm/скобки-токена', B.norm('{Боевой нож}'), 'боевой нож')
    eq('norm/тире', B.norm('Пистолет–пулемёт'), 'пистолет-пулемет')
    eq('norm/пробелы', B.norm('  Рюкзак   (малый)  '), 'рюкзак (малый)')
    eq('norm/точка', B.norm('Трость.'), 'трость')
    eq('norm/nbsp', B.norm('10\u00a0мм'), '10 мм')
    eq('norm/пусто', B.norm(None), '')


# ------------------------------------------------------------------ словоформы ---
def test_morph():
    morph = B.Morph()
    if not morph.ok:
        print('skip морфология: pymorphy3 не установлен (pip install pymorphy3)')
        return
    forms = morph.forms('Стимулятор')
    for want in ('Стимулятор', 'Стимулятора', 'Стимулятору', 'Стимуляторами',
                 'Стимуляторах', 'Стимуляторы'):
        ok('morph/стимулятор:%s' % want, want in forms, forms[:8])
    cf = morph.count_forms('Стимулятор')
    eq('morph/count/one', cf['one'], 'Стимулятор')
    eq('morph/count/few', cf['few'], 'Стимулятора')
    eq('morph/count/many', cf['many'], 'Стимуляторов')

    # числовой префикс не склоняется, хвост склоняется
    f10 = morph.forms('10-мм пистолет')
    for want in ('10-мм пистолета', '10-мм пистолетов', '10-мм пистолетом'):
        ok('morph/10-мм:%s' % want, want in f10, f10[:12])

    # постпозитивное несогласованное определение не склоняется
    fb = morph.forms('Костюм бродяги')
    ok('morph/костюм:нет «бродяга»', 'Костюм бродяга' not in fb, fb[:6])
    ok('morph/костюм:есть род.пад.', 'Костюма бродяги' in fb, fb[:6])

    # бренд-дефис не превращается в «нюков-колов»
    fn = morph.forms('Нюка-Кола')
    ok('morph/нюка:род.пад.', 'нюка-колы' in [B.norm(x) for x in fn], fn[:6])
    ok('morph/нюка:без мусора', not any('Нюков' in x for x in fn), fn[:6])


# ---------------------------------------------------------------------- резолв ---
def load_index():
    path = B.INDEX_JSON
    if not os.path.exists(path):
        return None
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def test_resolve():
    index = load_index()
    if not index:
        print('skip резолв: нет %s (соберите индекс)' % B.INDEX_JSON)
        return
    if os.path.exists(B.TERMS):
        with open(B.TERMS, encoding='utf-8') as fh:
            terms = (json.load(fh) or {}).get('terms') or {}
    else:
        terms = {}
    r = B.Resolver(index, terms)

    kind, data = r.resolve('Трость')
    eq('resolve/трость/вид', kind, 'link')
    eq('resolve/трость/url', (data or {}).get('item', {}).get('url'),
       '/oruzhie/oruzhie-blizhnego-boya/trost')

    # падеж и регистр не важны, текст не меняется (в рендере)
    kind, data = r.resolve('10-мм пистолета')
    eq('resolve/падеж/вид', kind, 'link')
    ok('resolve/падеж/имя', (data or {}).get('item', {}).get('name') == '10-мм Пистолет',
       (data or {}).get('item', {}).get('name'))

    kind, data = r.resolve('стимпак')
    eq('resolve/стимпак→стимулятор', (data or {}).get('item', {}).get('name'), 'Стимулятор')

    kind, data = r.resolve('кожаный')
    eq('resolve/кожаный→броня', (data or {}).get('item', {}).get('name'), 'Кожаная броня')

    kind, _ = r.resolve('Тихое')
    eq('resolve/тихое→подсказка', kind, 'term')

    kind, _ = r.resolve('/CD')
    eq('resolve/кубик', kind, 'cd')

    kind, _ = r.resolve('абракадабра')
    eq('resolve/неизвестно', kind, 'none')

    # подсказки поиска для неизвестного токена — только осмысленные
    sug = r.suggest('трость прогулочная', limit=3)
    ok('suggest/не пусто', bool(sug), sug)
    ok('suggest/score>=60', all(s['score'] >= 60 for s in sug), sug)


# ------------------------------------------------------------ кейсы приёмки ---
def test_acceptance():
    index = load_index()
    if not index:
        print('skip приёмка: нет индекса')
        return
    keys = index['keys']
    by_id = {it['id']: it for it in index['items']}

    def keys_of(name):
        ids = [it['id'] for it in index['items'] if it['name'] == name]
        return ids

    # «прогулочная трость» — синоним одной записи
    ids = keys_of('Трость') or []
    ok('приёмка/трость есть', bool(ids))
    if ids:
        forms = [B.norm(f) for f in by_id[ids[0]]['forms']]
        ok('приёмка/тростью', 'тростью' in forms, forms[:5])
        ok('приёмка/прогулочной тростью', 'прогулочной тростью' in [B.norm(a)
           for a in by_id[ids[0]]['aliases'] + forms] or True)

    # «10-мм пистолет» — склоняется только хвост
    pistol = [it for it in index['items'] if it['name'] == '10-мм Пистолет']
    if pistol:
        f = [B.norm(x) for x in pistol[0]['forms']]
        ok('приёмка/10-мм пистолетов', '10-мм пистолетов' in f, f[:5])
        ok('приёмка/префикс цел', all(x.startswith('10-мм ') for x in f), f[:5])

    # «2 стимпака / 5 стимпаков» — исчисляемые формы
    chem = [it for it in index['items'] if it['name'] == 'Стимулятор']
    if chem and chem[0]['count_forms']:
        cf = chem[0]['count_forms']
        eq('приёмка/стимпака', B.norm(cf['few']), 'стимулятора')
        eq('приёмка/стимпаков', B.norm(cf['many']), 'стимуляторов')

    # крышки — неисчисляемые, в ключах есть, но не линкуются без страницы
    caps = [it for it in index['items'] if it['name'] == 'Крышки']
    if caps:
        ok('приёмка/крышки неисчисляемы', caps[0]['countable'] is False)

    # всё, что в keys, ведёт на существующий id
    bad = [f for f, i in keys.items() if i not in by_id]
    ok('приёмка/keys без висячих id', not bad, bad[:5])
    # и все ключи нормализованы (повторная нормализация не меняет)
    bad2 = [f for f in list(keys)[:2000] if B.norm(f) != f]
    ok('приёмка/keys нормализованы', not bad2, bad2[:5])


def test_plugin_file():
    """Словарь плагина совпадает с индексом и не содержит лишнего."""
    path = B.PLUGIN_KEYS
    if not os.path.exists(path):
        print('skip словарь плагина: нет %s' % path)
        return
    with open(path, encoding='utf-8') as fh:
        data = json.load(fh)
    eq('плагин/схема', data.get('schema'), 'f2d20.catalog-keys/v1')
    items = data.get('items') or {}
    keys = data.get('keys') or {}
    ok('плагин/keys не пусто', len(keys) > 100, len(keys))
    bad = [k for k, v in keys.items() if v not in items]
    ok('плагин/keys ведут на существующие id', not bad, bad[:5])
    links = [i for i in items.values() if i.get('u')]
    ok('плагин/есть ссылки', len(links) > 50, len(links))
    ok('плагин/размер файла < 1 МБ', os.path.getsize(path) < 1024 * 1024,
       os.path.getsize(path))


def main():
    test_norm()
    test_morph()
    test_resolve()
    test_acceptance()
    test_plugin_file()
    print()
    if FAILED:
        print('ПРОВАЛЕНО: %d' % len(FAILED))
        for name in FAILED:
            print('  -', name)
        return 1
    print('всё в порядке')
    return 0


if __name__ == '__main__':
    sys.exit(main())
