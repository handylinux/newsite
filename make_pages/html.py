# -*- coding: utf-8 -*-
"""
html.py — строительные блоки утверждённой вёрстки каталога (шаблон брони
и оружия, «Гладкоствол v3» / «Кожаная броня v9» — эталоны).

Статья для Joomla = ФРАГМЕНТ HTML (без <html>/<style>/<script>/тулбара):
  строка 0: col-12 — заголовок страницы (по центру, без черты);
  строка 1: col-lg-5 картинка + col-lg-7 «Стандартный комплект» (черта)
            + сетка 2x2 карточек частей (у брони) / hstat-таблица (у оружия);
  строка 2: col-12 описание;
  строка 3: col-12 плашки-пояснения (опционально, может быть несколько);
  строка 4: col-12 «Варианты» (опционально, у брони с уровнями);
  строка 5+: секции модов (опционально): заголовок без черты + табы/аккордеоны.
Секции рисуются только если данные есть (1:1 с источником).

CSS и JS этих блоков — отдельные файлы assets/catalog.css и assets/catalog.js
(встраиваются в шаблон сайта/переназначения, в статью не попадают).
"""
import html

def esc(x):
    # quote=False: апострофы в текстах (Barre d'armature) не превращаются в &#x27;
    return html.escape(x, quote=False)

def cell(text):
    """Экранирует текст ячейки; токены ReReplacer ({/CD}, {Термин}) остаются
    как есть: на выводе Joomla их заменяет ReReplacer (sql/70, 25 правил)."""
    return esc(text)

def td(text, colspan=1):
    return {'tag': 'td', 'text': text, 'colspan': colspan}

def th_cell(text, colspan=1):
    return {'tag': 'th', 'text': text, 'colspan': colspan}

# ---------------------------------------------------------------- таблицы ---
def render_card(name, pairs):
    """Карточка части брони: пары (метка, значение)."""
    tr = ''.join('<tr><th>%s</th><td>%s</td></tr>' % (esc(a), esc(b)) for a, b in pairs)
    return ('<div class="col-12 col-md-6 part-cell"><h3 class="part-name">%s</h3>'
            '<table class="acard-table">%s</table></div>' % (esc(name), tr))

def render_variant(name, rws):
    """Вариантная таблица (Укреплённая/Тяжёлая): на мобильном НЕ транспонируется."""
    header = rws[0]
    th = ''.join('<th>%s</th>' % esc(c['text']) for c in header)
    body_rows = []
    for r in rws[1:]:
        tds = ''.join('<td>%s</td>' % esc(c['text']) for c in r[1:])
        body_rows.append('<tr><th>%s</th>%s</tr>' % (esc(r[0]['text']), tds))
    return ('<h3 class="var-name">%s</h3><table class="avar-table">'
            '<thead><tr>%s</tr></thead><tbody>%s</tbody></table>'
            % (esc(name), th, ''.join(body_rows)))

def render_hstat(rows):
    """Таблица характеристик оружия: пары метка (th) / значение (td)."""
    out = ['<table class="hstat-table"><tbody>']
    for label, value in rows:
        out.append('<tr><th>%s</th><td>%s</td></tr>' % (esc(label), cell(value)))
    out.append('</tbody></table>')
    return ''.join(out)

# ------------------------------------------------- мод-таблицы и аккордеоны -
def render_modtable(spo):
    """Таблица модов: heads + rows (ячейки {text, colspan})."""
    heads, rws = spo['heads'], spo['rows']
    th = ''.join('<th>%s</th>' % esc(h) for h in heads)
    trs = []
    for r in rws:
        idx, tds = 0, []
        for c in r:
            dh = heads[min(idx, len(heads) - 1)]
            cs = ' colspan="%d"' % c['colspan'] if c['colspan'] > 1 else ''
            tds.append('<td data-th="%s"%s>%s</td>' % (esc(dh), cs, cell(c['text'])))
            idx += c['colspan']
        trs.append('<tr>%s</tr>' % ''.join(tds))
    return ('<div class="tbl-scroll"><table class="amod bt-able">'
            '<thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>'
            % (th, ''.join(trs)))

def td(text, colspan=1):
    return {'tag': 'td', 'text': text, 'colspan': colspan}

def _accordions(spo_list):
    acc = ''.join('<div class="asp"><button class="asp-h" type="button">%s'
                  '<span class="asp-caret">&#9656;</span></button>'
                  '<div class="asp-b"><div class="asp-bi">%s</div></div></div>'
                  % (esc(s['title']), render_modtable(s)) for s in spo_list)
    return acc

def render_tabs(tab_titles, tabs, prefix=''):
    """Табы (#F2C74B, r6, active/hover — чёрный текст) + панели с аккордеонами.
    Каждая секция модов — своя область .atabs-block: табы одной секции
    не трогают панели другой (баг «пропадающей обшивки» X-01)."""
    lis = ''.join('<li data-tab="tp%s%d" class="%s"><a href="#">%s</a></li>'
                  % (prefix, i, 'active' if i == 0 else '', esc(tt))
                  for i, tt in enumerate(tab_titles))
    panes = []
    for i, spo_list in enumerate(tabs):
        panes.append('<div class="atab-pane%s" id="tp%s%d">%s</div>'
                     % (' active in' if i == 0 else '', prefix, i,
                        _accordions(spo_list)))
    return ('<div class="atabs-block"><ul class="atabs">%s</ul>'
            '<div class="atab-wrap">%s</div></div>'
            % (lis, ''.join(panes)))

def render_accsection(spo_list):
    """Секция модов без табов: один всегда видимый блок аккордеонов."""
    return ('<div class="atabs-block"><div class="atab-pane active in">%s</div></div>'
            % _accordions(spo_list))

# --------------------------------------------------------------- строки ----
TITLE_ROW = ('  <!-- Строка 0: заголовок страницы (по центру, без черты) -->\n'
             '  <div class="row">\n'
             '    <div class="col-12"><h2 id="own-title" class="page-title">%s</h2></div>\n'
             '  </div>\n')

HERO_ROW = ('  <!-- Строка 1: картинка + «Стандартный комплект» (карточки частей) -->\n'
            '  <div class="row">\n'
            '    <div class="col-12 col-lg-5 hero-img"><img alt="%s" src="%s"></div>\n'
            '    <div class="col-12 col-lg-7">\n'
            '      <div class="sec-block"><h3 class="sec">Стандартный комплект</h3>'
            '<div class="sec-line"></div></div>\n'
            '      <div class="row">\n%s\n      </div>\n'
            '    </div>\n  </div>\n')

DESCR_ROW = ('  <!-- Строка 2: описание -->\n'
             '  <div class="row"><div class="col-12">'
             '<p class="descr%s">%s</p></div></div>\n')

NOTE_ROW = ('  <!-- Строка 3: плашка-пояснение -->\n'
            '  <div class="row"><div class="col-12">'
            '<div class="note-block"><h2 class="note-title">%s</h2>'
            '<p class="note-text">%s</p></div></div></div>\n')

VARS_ROW = ('  <!-- Строка 4: заголовок «Варианты» + колонки вариантов -->\n'
            '  <div class="row">\n'
            '    <div class="col-12"><div class="sec-block"><h2 class="sec">Варианты</h2>'
            '<div class="sec-line"></div></div></div>\n'
            '    <div class="col-12 col-lg-6">%s</div>\n'
            '    <div class="col-12 col-lg-6">%s</div>\n'
            '  </div>\n')

MODS_ROW = ('  <!-- Строка модов: заголовок секции + табы/аккордеоны (макс. 1 открыт) -->\n'
            '  <div class="row">\n'
            '    <div class="col-12">\n'
            '      <div class="sec-block"><h2 class="sec">%s</h2></div>\n%s\n'
            '    </div>\n  </div>\n')

PART_EMPTY = ('<div class="col-12 col-md-6 part-cell part-empty">'
              '<!-- пустая ячейка сетки 2x2 --></div>')

def build_article(title, img_src, parts_html, descr=None,
                  notes=None, variants=None, mods=None):
    """Собирает фрагмент статьи. notes — список (заголовок, текст) плашек;
    variants — [var0_html, var1_html]; mods — [(заголовок секции, html)]."""
    rows = [TITLE_ROW % esc(title),
            HERO_ROW % (esc(title), img_src, parts_html)]
    if descr:
        rows.append(DESCR_ROW % ('', esc(descr)))
    else:
        rows.append(DESCR_ROW % (' ph', 'Описание будет добавлено позже.'))
    for n_title, n_text in (notes or []):
        rows.append(NOTE_ROW % (esc(n_title), esc(n_text)))
    if variants:
        rows.append(VARS_ROW % (variants[0], variants[1] or ''))
    for m_title, m_html in (mods or []):
        rows.append(MODS_ROW % (esc(m_title), m_html))
    return ('<div class="catalog"><div class="container">\n' + ''.join(rows) +
            '</div></div>\n')

# Заглушка слота картинки: пунктирный бокс с иконкой, как .ccard__img--empty в каталоге.
# Слот есть всегда и не схлопывается — правило вёрстки (RULES.md, «Фиксировано»).
HERO_EMPTY = ('<div class="hero-img--empty" role="img" aria-label="Изображения пока нет">'
              '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" '
              'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
              '<rect x="3" y="4" width="18" height="16" rx="2"></rect>'
              '<circle cx="8.5" cy="9.5" r="1.5"></circle>'
              '<path d="M21 15l-5-5L5 20"></path></svg></div>')


def build_weapon_article(title, img_src, hstat_html, descr=None,
                         notes=None, mods=None):
    """Оружие: строка 1 = 6+6 (заголовок+картинка | hstat-таблица),
    далее описание / плашка / табы слотов. «Назад в категорию» — от Joomla,
    в шаблон не входит."""
    head = ('  <!-- Строка 1: 6+6 — заголовок оружия и картинка | таблица характеристик -->\n'
            '  <div class="row">\n'
            '    <div class="col-12 col-lg-6 weapon-head">\n'
            '      <h2 id="own-title" class="page-title">%s</h2>\n'
            '      <div class="hero-img">%s</div>\n'
            '    </div>\n'
            '    <div class="col-12 col-lg-6">%s</div>\n'
            '  </div>\n' % (esc(title),
                            (('<img alt="%s" src="%s" loading="lazy" decoding="async">'
                              % (esc(title), img_src)) if img_src else HERO_EMPTY),
                            hstat_html))
    rows = [head]
    if descr:
        rows.append(DESCR_ROW % ('', esc(descr)))
    for n_title, n_text in (notes or []):
        rows.append(NOTE_ROW % (esc(n_title), esc(n_text)))
    for m_title, m_html in (mods or []):
        rows.append(MODS_ROW % (esc(m_title), m_html))
    return ('<div class="catalog"><div class="container">\n' + ''.join(rows) +
            '</div></div>\n')
