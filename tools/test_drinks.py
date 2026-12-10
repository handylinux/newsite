#!/usr/bin/env python3
"""
test_drinks.py — приёмка страниц раздела «Напитки».

Проверяем вёрстку и данные, а не «красоту»: раскладку 7+4, семь строк
характеристик в нужном порядке, отсутствие мусора (i18n-ключи вида
itemEffects.drinks.*, «None», незакрытые теги), поведение заглушек.

  python3 tools/test_drinks.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from make_pages.drinks import build_page, rows, LABELS   # noqa: E402

DATA = ROOT / 'overrides' / 'drinks.json'
fails = 0
passed = 0


def ok(name, cond, extra=''):
    global fails, passed
    if cond:
        passed += 1
        print('ok   ' + name)
    else:
        fails += 1
        print('FAIL ' + name + ((' | ' + str(extra)) if extra else ''))


def main():
    items = json.loads(DATA.read_text(encoding='utf-8'))['items']
    ok('данных: 22 позиции', len(items) == 22, len(items))

    for it in items:
        page = build_page(it)
        tag = it['name']

        ok('раскладка 7+4: ' + tag,
           'class="col-12 col-lg-7 drink-head"' in page
           and 'class="col-12 col-lg-4 drink-stats"' in page)

        pairs = rows(it)
        ok('строк характеристик 7: ' + tag, len(pairs) == 7, len(pairs))
        ok('порядок меток: ' + tag, [p[0] for p in pairs] == LABELS,
           [p[0] for p in pairs])
        ok('ячеек th/td поровну: ' + tag,
           page.count('<th>') == 7 and page.count('<td') == 7,
           (page.count('<th>'), page.count('<td')))
        ok('эффект размечен для левого края: ' + tag,
           page.count('<td class="eff">') == 1, page.count('<td class="eff">'))

        # шапка статьи не должна содержать лишнего
        ok('без html/script/style: ' + tag,
           '<html' not in page and '<script' not in page and 'style=' not in page)
        ok('без i18n-ключей: ' + tag, absent(page, r'itemEffects\.'))
        ok('без None: ' + tag, absent(page, r'>None<'))
        ok('закрытых div столько же: ' + tag,
           page.count('<div') == page.count('</div>'))

        # заглушки
        if not it.get('image'):
            ok('место под картинку: ' + tag, 'class="img-slot"' in page)
        if not it.get('descr'):
            ok('место под текст: ' + tag, 'class="descr ph"' in page)

        # значения: вес с запятой, флаги да/нет
        w = dict(pairs)['ВЕС']
        ok('вес с запятой: ' + tag, '.' not in w, w)
        ok('флаги да/нет: ' + tag,
           dict(pairs)['АЛКОГОЛЬ'] in ('да', 'нет')
           and dict(pairs)['ОБЛУЧЕНА'] in ('да', 'нет'))

    # содержание данных: что реально есть в источнике
    by = {i['name']: i for i in items}
    ok('эффекты у 21 из 22', sum(1 for i in items if i.get('effect')) == 21,
       sum(1 for i in items if i.get('effect')))
    ok('Нюка-Кола: ОЗ из текста эффекта',
       by['Нюка-Кола']['hp'] == 2 and by['Нюка-Кола'].get('hp_source') == 'effect',
       by['Нюка-Кола'].get('hp'))
    ok('освежающий напиток: 11 ОЗ', by['Освежающий напиток']['hp'] == 11)
    ok('пиво: алкоголь, 0 ОЗ',
       by['Пиво']['alcohol'] is True and by['Пиво']['hp'] == 0)

    print()
    if fails:
        print('ПРОВАЛЕНО: %d (пройдено %d)' % (fails, passed))
        return 1
    print('всё в порядке (%d)' % passed)
    return 0


def absent(page, pattern):
    return re.search(pattern, page) is None


if __name__ == '__main__':
    sys.exit(main())
