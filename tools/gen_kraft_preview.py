# -*- coding: utf-8 -*-
"""gen_kraft_preview.py — самодостаточное превью страниц крафта для владельца.

Собирает один HTML (стили сайта встроены, фон листа — data URI), в котором
показаны: страница рецепта с явными материалами, страница рецепта без
материалов (по материалоёмкости), страница с незаполненной редкостью,
список-таблица категории (6+) и список-перечисление подгруппы (≤5).

Запись: prototypes/kraft/preview.html
"""
import base64
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(os.path.dirname(ROOT), 'prototypes', 'recepty', 'site')
OUT = os.path.join(os.path.dirname(ROOT), 'prototypes', 'kraft', 'preview.html')

sys.path.insert(0, ROOT)
from make_pages.recipes import (build_recipe_page, build_index_page, load_book,
                               load_companion, recipes_of)   # noqa: E402

AMP_NOTE = ('Рецептов боеприпасов в основной книге правил нет: данные взяты из '
            'companion и не являются книжными (отмечены звёздочкой).')

EXTRA_CSS = """
body{font-family:Inter,"Segoe UI",Arial,sans-serif;margin:0}
.sheet{background-size:cover;background-repeat:no-repeat;background-position:center top;
       padding:34px 0 46px}
.varlabel{font:700 13px/1 Inter,Arial,sans-serif;letter-spacing:.08em;
          text-transform:uppercase;color:#6f6a60;margin:34px 0 10px}
.pagetag{font:700 12px/1 Inter,Arial,sans-serif;letter-spacing:.1em;
         text-transform:uppercase;color:#8a8478;margin:26px 0 6px}
.hstat-table td p.ing{margin:0 0 2px}
.hstat-table td p.ing:last-child{margin-bottom:0}
ul.craft-list{margin:0;padding-left:18px}
ul.craft-list li{margin:2px 0}
"""


def data_uri(path):
    with open(path, 'rb') as f:
        return 'data:image/jpeg;base64,' + base64.b64encode(f.read()).decode()


def data_uri_webp(path):
    with open(path, 'rb') as f:
        return 'data:image/webp;base64,' + base64.b64encode(f.read()).decode()


def main():
    book = load_book()
    by_name = {r['name']: r for r in book['recipes']}

    preparaty = recipes_of('preparaty', book)
    drinki = recipes_of('napitki', book)

    # подгруппа ≤5: модификации трости (2 записи)
    small = [r for r in recipes_of('mod-oruzhiya', book)
             if (r['subgroup'] or '').upper().startswith('МОДИФИКАЦИИ ТРОСТИ')]

    art = data_uri_webp(os.path.join(os.path.dirname(OUT), 'sample-art.webp'))
    samples = [
        ('страница рецепта: картинка из каталога сайта (images/hero/<алиас>.webp)',
         build_recipe_page(by_name['Запечёный Дутень'], book, img_src=art)),
        ('страница рецепта: картинки нет — слот с заглушкой; материалы указаны в книге',
         build_recipe_page(by_name['Антибиотики'], book, img_src='')),
        ('страница рецепта: материалы выводятся из материалоёмкости',
         build_recipe_page([r for r in book['recipes']
                            if r['name'] == 'Усиленный'][0], book, img_src='')),
        ('страница рецепта: в книге не заполнена редкость',
         build_recipe_page(by_name['Стейк из Гнуса'], book, img_src='')),
        ('страница рецепта из companion',
         build_recipe_page(
             [r for r in recipes_of('boepripasy', book, load_companion())
              if r['name'] == 'Патрон .38'][0], book, img_src='')),
        ('список категории 6+ — таблица по дизайну книги',
         build_index_page('preparaty', preparaty,
                          {r['name']: '#' + str(i) for i, r in enumerate(preparaty)})),
        ('категория из companion: рецептов в книге нет — строка-пояснение',
         build_index_page('boepripasy',
                          recipes_of('boepripasy', book, load_companion()),
                          None, AMP_NOTE)),
    ]

    boot = open(os.path.join(SITE, 'bootstrap.min.css'), encoding='utf-8',
                errors='replace').read()
    custom = open(os.path.join(SITE, 'custom.css'), encoding='utf-8',
                  errors='replace').read()
    bg = data_uri(os.path.join(SITE, 'main-background.jpg'))

    parts = ['<!doctype html><html lang="ru"><head><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             '<title>Крафт — превью вёрстки</title>',
             '<style>%s</style>' % boot,
             '<style>%s</style>' % custom,
             '<style>%s</style>' % EXTRA_CSS,
             '<style>.sheet{background-image:url("%s")}</style>' % bg,
             '</head><body><div class="sheet">']
    for label, html in samples:
        parts.append('<div class="pagetag">%s</div>' % label)
        parts.append(html)
    parts.append('</div></body></html>')

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('\n'.join(parts))
    print('превью:', os.path.relpath(OUT, os.path.dirname(ROOT)),
          '%.0f КБ' % (os.path.getsize(OUT) / 1024))


if __name__ == '__main__':
    main()
