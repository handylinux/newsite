# -*- coding: utf-8 -*-
"""
drinks.py — страницы раздела «Напитки» (22 позиции).

Вёрстка — вариант оружейной страницы, но строкой 7+4 (решение владельца):

  строка 1: col-lg-7 — заголовок + картинка; col-lg-4 — вертикальная таблица
            характеристик (метка / значение, как .hstat-table у оружия);
  строка 2: col-12 — место под текст (пока плашка-заглушка, правится в Joomla).

Отличия от еды: у еды картинка 5 + описание 7 и горизонтальная таблица на
7 колонок; здесь таблица вертикальная и стоит рядом с картинкой.

Данные — overrides/drinks.json (сборка: companion consumables/drinks.json +
i18n/ru-RU + тексты эффектов из companion docs/reference-data/consumables.json,
категория «Напитки»). Ничего не сочиняем: чего нет в данных — прочерк.
"""
import html

# вертикальная таблица: порядок и подписи — как у еды, только развёрнуто
LABELS = ['ЭФФЕКТ', 'ВОССТАНАВЛИВАЕТ ОЗ', 'ОБЛУЧЕНА', 'АЛКОГОЛЬ',
          'ВЕС', 'ЦЕНА', 'РЕДКОСТЬ']


def esc(x):
    """quote=False: апострофы и кавычки в тексте эффектов не портим."""
    return html.escape('' if x is None else str(x), quote=False)


def _num(x, unit=''):
    if x is None or x == '':
        return '—'
    if isinstance(x, float):
        s = ('%g' % x).replace('.', ',')
    else:
        s = str(x)
    return s + unit


def _flag(x):
    return 'да' if x else 'нет'


def rows(item):
    """Пары (метка, значение) для вертикальной таблицы — 7 строк."""
    effect = item.get('effect') or item.get('positive_label') or ''
    return [
        (LABELS[0], effect or '—'),
        (LABELS[1], _num(item.get('hp'))),
        (LABELS[2], _flag(item.get('irradiated'))),
        (LABELS[3], _flag(item.get('alcohol'))),
        (LABELS[4], _num(item.get('weight'))),
        (LABELS[5], _num(item.get('cost'))),
        (LABELS[6], _num(item.get('rarity'))),
    ]


def hstat_html(pairs):
    tr = []
    for i, (a, b) in enumerate(pairs):
        cls = ' class="eff"' if i == 0 else ''      # эффект — длинный текст
        tr.append('<tr><th>%s</th><td%s>%s</td></tr>' % (esc(a), cls, esc(b)))
    return '<table class="hstat-table"><tbody>%s</tbody></table>' % ''.join(tr)


def hero_html(img_src=None, alt=''):
    """Картинка или зарезервированное место под неё (пока картинок нет)."""
    if img_src:
        return ('<div class="hero-img"><img alt="%s" src="%s"></div>'
                % (esc(alt), esc(img_src)))
    return ('<div class="hero-img"><div class="img-slot">'
            '<span>Место для картинки</span></div></div>')


DESCR_PH = 'Описание будет добавлено позже.'


def build_page(item, img_src=None, descr=None):
    """Фрагмент статьи Joomla (без <html>/<style>/<script>)."""
    title = item['name']
    parts = ['<div class="catalog"><div class="container">\n']

    parts.append('  <!-- Строка 1: 7+4 — заголовок и картинка | характеристики -->\n')
    parts.append('  <div class="row">\n')
    parts.append('    <div class="col-12 col-lg-7 drink-head">\n')
    parts.append('      <h2 id="own-title" class="page-title">%s</h2>\n' % esc(title))
    parts.append('      %s\n' % hero_html(img_src, alt=title))
    parts.append('    </div>\n')
    parts.append('    <div class="col-12 col-lg-4 drink-stats">%s</div>\n' % hstat_html(rows(item)))
    parts.append('  </div>\n')

    parts.append('  <!-- Строка 2: место под текст -->\n')
    if descr:
        parts.append('  <div class="row"><div class="col-12">'
                     '<p class="descr">%s</p></div></div>\n' % esc(descr))
    else:
        parts.append('  <div class="row"><div class="col-12">'
                     '<p class="descr ph">%s</p></div></div>\n' % DESCR_PH)

    parts.append('</div></div>')
    return ''.join(parts)
