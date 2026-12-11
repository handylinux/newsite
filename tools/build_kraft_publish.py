# -*- coding: utf-8 -*-
"""build_kraft_publish.py — данные для заливки раздела «Крафт» в Joomla.

Собирает out/kraft/publish.json:
  categories — «Крафт» + 9 категорий;
  articles   — 344 рецепта (title, alias, слаг категории, тело, порядок);
  menu       — пункт «Крафт» и 9 витрин категорий.

Алиас: если рецепт уже есть в каталоге сайта (datacache/site-titles.json),
берём алиас той статьи — тогда витрина сразу находит картинку
images/cards/<алиас>.webp. Иначе — транслит слага. Повторы разрешаются
суффиксом -2, -3.

  python3 tools/build_kraft_publish.py
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KRAFT = os.path.join(ROOT, 'out', 'kraft')

TRANSLIT = {
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e',
    'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'j', 'к': 'k', 'л': 'l', 'м': 'm',
    'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
    'ф': 'f', 'х': 'kh', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'shch',
    'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
}

MENU_PARAMS = {
    'layout_type': 'blog',
    'num_leading_articles': 0,
    'num_intro_articles': '48',
    'num_columns': '3',
    'multi_column_order': '1',
    'num_links': 0,
    'show_pagination': '1',
    'show_pagination_results': '1',
    'show_title': '1',
    'show_category_title': '1',
    'pageclass_sfx': 'vitrina',
}


def translit(s):
    out = [TRANSLIT.get(ch, ch) for ch in (s or '').lower()]
    s = re.sub(r'[^a-z0-9]+', '-', ''.join(out)).strip('-')
    return s or 'recipe'


def norm(s):
    s = (s or '').lower().replace('ё', 'е')
    s = re.sub(r'[^a-zа-я0-9]+', ' ', s)
    return ' '.join(s.split())


def key(s):
    n = norm(s)
    m = re.match(r'(.+?) разбавленный$', n)
    if m:
        n = 'разбавленный ' + m.group(1)
    return n


def site_alias_map():
    path = os.path.join(ROOT, 'datacache', 'site-titles.json')
    if not os.path.exists(path):
        return {}
    out = {}
    for r in json.load(open(path, encoding='utf-8')):
        if r.get('state') == '1':
            out.setdefault(key(r['title']), r['alias'])
    return out


def main():
    index = json.load(open(os.path.join(KRAFT, 'index.json'), encoding='utf-8'))
    art = json.load(open(os.path.join(ROOT, 'overrides', 'kraft-art.json'),
                         encoding='utf-8')) if os.path.exists(
                             os.path.join(ROOT, 'overrides', 'kraft-art.json')) else {}
    site = site_alias_map()

    categories = [{'title': 'Крафт', 'alias': 'kraft', 'parent_alias': None}]
    for slug in index['_order']:
        categories.append({'title': index[slug]['title'], 'alias': slug,
                           'parent_alias': 'kraft'})

    used = set()
    articles = []
    for slug in index['_order']:
        for pos, r in enumerate(index[slug]['recipes'], 1):
            body_path = os.path.join(KRAFT, r['slug'] + '.html')
            if not os.path.exists(body_path):
                raise SystemExit('нет файла ' + body_path)
            alias = site.get(key(r['name'])) or translit(r['slug'])
            base = alias
            n = 1
            while alias in used:
                n += 1
                alias = '%s-%d' % (base, n)
            used.add(alias)
            articles.append({
                'title': r.get('title') or r['name'],
                'alias': alias,
                'category': slug,
                'ordering': pos,
                'body': open(body_path, encoding='utf-8').read(),
                'art': art.get(r['name']) or '',
            })

    # Меню в шапке сайта — secondmenu (модуль «Новое fallout menu»); mainmenu
    # выводится в сайдбаре, поэтому пункты ставим в secondmenu.
    menu = [{'menutype': 'secondmenu', 'title': 'Крафт', 'alias': 'kraft', 'parent_alias': None,
             'view': 'categories', 'category': 'kraft',
             'params': {'pageclass_sfx': '', 'show_category_title': '1'}}]
    for slug in index['_order']:
        menu.append({'menutype': 'secondmenu', 'title': index[slug]['title'],
                     'alias': 'kraft-' + slug,
                     'parent_alias': 'kraft', 'view': 'category',
                     'category': slug, 'params': dict(MENU_PARAMS)})

    data = {'categories': categories, 'articles': articles, 'menu': menu}
    out = os.path.join(KRAFT, 'publish.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    with_art = sum(1 for a in articles if a['art'])
    print('категорий: %d, статей: %d (с картинкой %d), пунктов меню: %d'
          % (len(categories), len(articles), with_art, len(menu)))
    print('файл:', os.path.relpath(out, ROOT), '%.0f КБ'
          % (os.path.getsize(out) / 1024))


if __name__ == '__main__':
    main()
