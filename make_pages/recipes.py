# -*- coding: utf-8 -*-
"""recipes.py — страницы КРАФТА по «Списку рецептов» книги (стр. 213–229).

Данные: overrides/book-recipes.json (книга — приоритет) + боеприпасы из
overrides/recipes-dump.json с пометкой «вне основной книги».

Модель страницы рецепта повторяет оружие (6+6, как в макете recepty/site/reuse.html):
  строка 1: заголовок + слот картинки | таблица рецепта (.hstat-table);
  таблица: Ингредиенты (параграф на ингредиент), Проверка, Сложность, Редкость.
Столбцы «Время» и «Результат» не выводятся: в книге их нет, а выход по броску
владелец решил не показывать.

Страницы-списки категорий: ≤5 пунктов — списком, 6+ — таблицей по дизайну книги.

Использование:
  python -m make_pages.recipes --build        # собрать out/kraft/*.html
  python -m make_pages.recipes --preview      # собрать превью прототипа
"""
import json
import os
import re
import unicodedata

from .html import esc, build_weapon_article, render_hstat

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ── структура раздела «Крафт»: категория -> (раздел книги, подгруппы или None)
CRAFT = [
    ('eda', 'Еда', [('СТАНЦИЯ ПРИГОТОВЛЕНИЯ ПИЩИ', ['ВЕРСТАК', 'ЕДА'])]),
    ('napitki', 'Напитки', [('СТАНЦИЯ ПРИГОТОВЛЕНИЯ ПИЩИ', ['НАПИТКИ'])]),
    ('preparaty', 'Препараты', [('ХИМИЧЕСКАЯ ЛАБОРАТОРИЯ', None),
                                ('ШПРИЦЫ ДЛЯ ИНЪЕКЦИОННОГО КАРАБИНА', None)]),
    ('vzryvchatka', 'Взрывчатка', [('ВЗРЫВЧАТКА', None)]),
    ('mod-oruzhiya', 'Модификации оружия', [('ОРУЖЕЙНЫЙ ВЕРСТАК', None)]),
    ('mod-broni', 'Модификации брони', [('ВЕРСТАК ДЛЯ БРОНИ', None)]),
    ('mod-silovoj', 'Модификации силовой брони',
     [('СТАНЦИЯ ОБСЛУЖИВАНИЯ СИЛОВОЙ БРОНИ', None)]),
    ('mod-robotov', 'Модули роботов', [('ВЕРСТАК ДЛЯ РОБОТОВ', None)]),
    ('boepripasy', 'Боеприпасы', []),  # только companion — помечаем источник
]

CAT_TITLE = {c[0]: c[1] for c in CRAFT}


def slugify(s):
    s = unicodedata.normalize('NFKC', s or '').lower().replace('ё', 'е')
    s = re.sub(r'[^a-zа-я0-9]+', '-', s).strip('-')
    return s or 'recipe'


def unique_slug(recipe, used):
    """Слаг уникален: имя + подгруппа (в книге 26 повторяющихся имён).
    «ВЕРСТАК» у станции приготовления пищи — артефакт разбора шапки, в слаг не идёт."""
    subgroup = recipe.get('subgroup')
    if subgroup == 'ВЕРСТАК':
        subgroup = None
    base = slugify('%s %s' % (recipe['name'], subgroup) if subgroup
                   else recipe['name'])
    slug = base
    n = 1
    while slug in used:
        n += 1
        slug = '%s-%d' % (base, n)
    used.add(slug)
    return slug


def load_book():
    return json.load(open(os.path.join(ROOT, 'overrides/book-recipes.json'),
                          encoding='utf-8'))


ART_MAP = os.path.join(ROOT, 'overrides/kraft-art.json')


def recipe_art(name):
    """Картинка рецепта: превью из каталога сайта (images/hero|carts/<алиас>).
    Нет файла — слот показывает заглушку, вёрстка не едет."""
    try:
        arts = json.load(open(ART_MAP, encoding='utf-8'))
    except (OSError, ValueError):
        return ''
    return arts.get(name) or ''


def load_companion():
    p = os.path.join(ROOT, 'overrides/recipes-dump.json')
    if not os.path.exists(p):
        return {'recipes': []}
    return json.load(open(p, encoding='utf-8'))


# в книге эти три названия набраны как «Обычные Материалы» / «Редкие материалы»;
# в данных храним как напечатано, а выводим единообразно
MATERIAL_CASE = {'Обычные Материалы': 'Обычные материалы',
                 'Необычные Материалы': 'Необычные материалы',
                 'Редкие Материалы': 'Редкие материалы'}


def material_name(name):
    return MATERIAL_CASE.get(name, name)


def ingredients(recipe, book):
    """Материалы рецепта: явные из книги, иначе — по материалоёмкости (стр. 213)."""
    if recipe['materials']:
        return [(material_name(m['name']), m['count']) for m in recipe['materials']]
    table = book['materials_by_complexity']
    rows = table.get(str(recipe['complexity'])) or table.get('7')
    return [(material_name(m['name']), m['count']) for m in rows or []]


CRAFT_ATTRIBUTE = 'ИНТ'


def check_text(recipe):
    """«Проверка» — атрибут + навык: «ИНТ + Наука». Перки в проверку не входят,
    они выводятся отдельной строкой «Перки»."""
    if recipe['skill']:
        return '%s + %s' % (CRAFT_ATTRIBUTE, recipe['skill'])
    return CRAFT_ATTRIBUTE


PERK_LEVELS = os.path.join(ROOT, 'overrides/perk-levels.json')


def _perk_levels():
    """Уровни по рангам: {'Бронник': [1, 5, 9, 13], ...}. Файл-справочник,
    правится без кода: overrides/perk-levels.json."""
    try:
        with open(PERK_LEVELS, encoding='utf-8') as f:
            return json.load(f)['perks']
    except (OSError, ValueError, KeyError):
        return {}


def perk_label(cell, levels=None):
    """«Бронник 3» -> «Бронник 3 (уровень 10+)». Ячейка с двумя перками
    («Кузнец 3, Наука! 1») остаётся как в книге — по решению владельца."""
    if ',' in cell:
        return cell
    m = re.match(r'^(?P<name>.+?)\s+(?P<rank>\d+)$', cell.strip())
    if not m:
        return cell
    rank_levels = (levels or _perk_levels()).get(m.group('name'), {}).get('levels') or []
    rank = int(m.group('rank'))
    if 0 < rank <= len(rank_levels):
        return '%s (уровень %s+)' % (cell, rank_levels[rank - 1])
    return cell


def perks_text(recipe, levels=None):
    levels = _perk_levels() if levels is None else levels
    return ', '.join(perk_label(c, levels) for c in (recipe['perks'] or []))


def render_recipe_table(recipe, book):
    """Таблица рецепта: .hstat-table, пары метка/значение (как у оружия)."""
    ing = ingredients(recipe, book)
    ing_html = ''.join('<p class="ing">%s ×%s</p>'
                       % (esc(name), '' if count is None else count)
                       for name, count in ing) or '<p class="ing">—</p>'
    out = ['<table class="hstat-table wep-auto"><tbody>']
    out.append('<tr><th>Ингредиенты</th><td>%s</td></tr>' % ing_html)
    out.append('<tr><th>Проверка</th><td>%s</td></tr>' % esc(check_text(recipe)))
    if recipe['perks']:
        out.append('<tr><th>Перки</th><td>%s</td></tr>' % esc(perks_text(recipe)))
    out.append('<tr><th>Сложность</th><td>%s</td></tr>'
               % (recipe['complexity'] if recipe['complexity'] else '—'))
    out.append('<tr><th>Редкость</th><td>%s</td></tr>'
               % (esc(recipe['rarity']) if recipe['rarity'] else '—'))
    out.append('</tbody></table>')
    return ''.join(out)


CONSUMABLE_SECTIONS = {'ХИМИЧЕСКАЯ ЛАБОРАТОРИЯ', 'ВЗРЫВЧАТКА',
                       'ШПРИЦЫ ДЛЯ ИНЪЕКЦИОННОГО КАРАБИНА',
                       'СТАНЦИЯ ПРИГОТОВЛЕНИЯ ПИЩИ', 'ВЕРСТАК', 'companion'}


SKILL_CASE = {'РЕМОНТ': 'Ремонт', 'НАУКА': 'Наука', 'ВЗРЫВЧАТКА': 'Взрывчатка',
              'ВЫЖИВАНИЕ': 'Выживание'}


def comp_skill(text):
    return SKILL_CASE.get((text or '').strip().upper(), text)


def comp_perk(perk):
    """companion пишет перки капсом и хранит ранг отдельно: ПАТРОНЩИК + 1 → Патронщик 1."""
    name = (perk.get('name_ru') or '').strip()
    if name.isupper():
        name = name.capitalize()
    rank = perk.get('rank')
    return '%s %s' % (name, rank) if rank else name


def page_title(recipe):
    """У модов название без слота нечитаемо («Усиленный») — ставим слот в заголовок;
    у расходников подгруппа дублирует категорию, поэтому только имя."""
    if recipe.get('subgroup') and recipe.get('section') not in CONSUMABLE_SECTIONS:
        return '%s: %s' % (recipe['subgroup'].capitalize(), recipe['name'])
    return recipe['name']


def build_recipe_page(recipe, book, img_src=None):
    """Страница рецепта: 6+6, картинка слева, таблица справа (как у оружия)."""
    title = page_title(recipe)
    if img_src is None:
        img_src = recipe_art(recipe['name'])
    return build_weapon_article(title, img_src, render_recipe_table(recipe, book))


# ── страницы-списки ---------------------------------------------------------
TABLE_HEAD = ('<div class="tbl-scroll kraft-idx"><table class="amod bt-able">'
              '<thead><tr><th>Предмет</th><th>Сложность</th><th>Навык</th>'
              '<th>Редкость</th></tr></thead><tbody>')


def build_index_page(cat_slug, recipes, links=None, note=None):
    """Список рецептов категории: до 5 — списком, 6+ — таблицей по дизайну книги."""
    title = CAT_TITLE.get(cat_slug, cat_slug)
    links = links or {}
    head = ('  <div class="row"><div class="col-12">'
            '<h2 id="own-title" class="page-title">%s</h2></div></div>\n' % esc(title))
    if note:
        head += ('  <div class="row"><div class="col-12">'
                 '<p class="kraft-src">%s</p></div></div>\n' % note)
    if len(recipes) <= 5:
        items = ''.join('<li>%s — сл. %s</li>'
                        % (esc(r['name']), r['complexity']) for r in recipes)
        body = ('  <div class="row"><div class="col-12">'
                '<ul class="craft-list">%s</ul></div></div>\n' % items)
    else:
        rows = []
        for r in recipes:
            href = links.get(id(r)) or links.get(r['name'])
            name = ('<a href="%s">%s</a>' % (href, esc(r['name'])) if href
                    else esc(r['name']))
            mark = ('<sup>*</sup>' if 'companion' in (r.get('source') or '')
                    else '')
            rows.append('<tr><td>%s%s</td><td>%s</td><td>%s</td><td>%s</td></tr>'
                        % (name, mark, r['complexity'] or '—',
                           esc(r['skill'] or '—'), esc(r['rarity'] or '—')))
        body = ('  <div class="row"><div class="col-12">%s%s</tbody></table></div></div>\n'
                % (TABLE_HEAD, ''.join(rows)))
    return ('<div class="catalog"><div class="container">\n' + head + body +
            '</div></div>\n')


# ── выборки ---------------------------------------------------------------
def recipes_of(cat_slug, book, comp=None):
    """Рецепты категории в порядке книги (боеприпасы — из companion с пометкой)."""
    spec = next((c for c in CRAFT if c[0] == cat_slug), None)
    if not spec:
        return []
    out = []
    for section, subs in spec[2]:
        for r in book['recipes']:
            if r['section'] != section:
                continue
            if subs is not None and r['subgroup'] not in subs:
                continue
            r = dict(r)
            r['source'] = 'книга, стр. %s' % r['page']
            out.append(r)
    if cat_slug == 'boepripasy' and comp:
        for r in comp['recipes']:
            if r['category'] != 'ammo':
                continue
            out.append({'name': r.get('name_ru'), 'section': 'companion',
                        'subgroup': 'Боеприпасы',
                        'complexity': r['check'].get('complexity'),
                        'skill': comp_skill(r['check'].get('skill_ru')),
                        'rarity': r['check'].get('rarity_ru'),
                        'perks': [comp_perk(p) for p in r['check'].get('perks') or []],
                        'materials': [{'name': m.get('name_ru'), 'count': m.get('count')}
                                      for m in r['materials']],
                        'page': None, 'source': 'companion, вне основной книги'})
    return out


def build_all(dest=None):
    book = load_book()
    comp = load_companion()
    dest = dest or os.path.join(ROOT, 'out', 'kraft')
    os.makedirs(dest, exist_ok=True)
    index = {'_order': [c[0] for c in CRAFT]}
    for cat_slug, title, _ in CRAFT:
        rows = recipes_of(cat_slug, book, comp)
        used = set()
        slugs = []
        for r in rows:
            r['slug'] = unique_slug(r, used)
            slugs.append(r['slug'])
        index[cat_slug] = {'title': title, 'count': len(rows),
                           'recipes': [{'name': r['name'], 'title': page_title(r),
                                        'slug': r['slug'],
                                        'complexity': r['complexity'],
                                        'page': r.get('page')} for r in rows]}
        links = {r['name']: r['slug'] + '.html' for r in rows}
        note = None
        if cat_slug == 'boepripasy':
            note = ('Рецептов боеприпасов в основной книге правил нет: данные взяты '
                    'из companion и не являются книжными (отмечены звёздочкой).')
        with open(os.path.join(dest, cat_slug + '.html'), 'w', encoding='utf-8') as f:
            f.write(build_index_page(cat_slug, rows, links, note))
        for r in rows:
            with open(os.path.join(dest, r['slug'] + '.html'), 'w',
                      encoding='utf-8') as f:
                f.write(build_recipe_page(r, book))
    json.dump(index, open(os.path.join(dest, 'index.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return index


if __name__ == '__main__':
    import sys
    if '--preview' in sys.argv:
        from tools.gen_kraft_preview import main as preview_main
        preview_main()
    else:
        idx = build_all()
        total = 0
        for k in idx['_order']:
            v = idx[k]
            total += v['count']
            print('%-16s %-30s %d' % (k, v['title'], v['count']))
        print('итого страниц рецептов:', total)
