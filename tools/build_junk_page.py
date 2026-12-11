#!/usr/bin/env python3
"""build_junk_page.py — страница «Хлам» из данных компаньона.

Источник: <F2D20_REPO>/scripts/scrap-source.json (таблицы d20 хлама + материалы).
Выход:   out/kraft/hlam.html — HTML статьи (9 таблиц, якоря на строки).

Правила вёрстки (решения владельца):
  • хлам не имеет статей и артов — только таблицы;
  • вес показывается как в книге (число или «менее 1»), в расчётах не участвует;
  • редкость отдельной колонкой не выводится: сложность разбора показывается
    числом кубиков {/CD} (сколько успехов нужно);
  • у каждой строки id="junk_<key>" — на него ссылаются рецепты и материалы.
"""
from __future__ import annotations

import html
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'out' / 'kraft'
REPO = Path(os.environ.get('F2D20_REPO', '/tmp/f2c'))

# Порядок и заголовки книжных таблиц (d20 → таблица)
ORDER = [
    ('animal',     '1–4',   'Продукты животного происхождения и еда'),
    ('household1', '5',     'Домашний хлам I'),
    ('household2', '6',     'Домашний хлам II'),
    ('household3', '7',     'Домашний хлам III'),
    ('household4', '8',     'Домашний хлам IV'),
    ('sporting',   '9–12',  'Спортивные товары'),
    ('science',    '13–14', 'Научный хлам'),
    ('medical',    '15–16', 'Медицинский хлам'),
    ('workplace',  '17–20', 'Рабочий хлам'),
]


def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def weight(w) -> str:
    """Вес как в книге: число или «менее 1»."""
    if isinstance(w, str):
        return 'менее 1' if w.strip() in ('<1', '< 1') else esc(w)
    return str(w)


def dc_cell(dc: int) -> str:
    return f'{dc}&nbsp;{{/CD}}'


def mat_name(key: str, mats: dict) -> str:
    return esc(mats.get(key, {}).get('ru', key))


def effect_html(eff: dict, mats: dict) -> str:
    """Дополнительный материал: +1 Клей, «+1 Дерево или Гребни», пометка «один раз»."""
    if not eff:
        return ''
    if 'options' in eff:
        parts = [f'+{o.get("count", 1)} {mat_name(o.get("m", ""), mats)}' for o in eff['options']]
        txt = ' или '.join(parts)
    else:
        txt = f'+{eff.get("count", 1)} {mat_name(eff.get("m", ""), mats)}'
        if eff.get('anyOnce'):
            txt += ' (один раз)'
    return f' <span class="junk-extra">{txt}</span>'


def comp_html(c: dict, mats: dict) -> str:
    """Компонент разбора: фиксированное количество или кости ({/CD} = успехи)."""
    name = mat_name(c.get('m', ''), mats)
    bits = []
    if c.get('base') is not None:
        bits.append(f'×{c["base"]}')
    if c.get('count') is not None:
        bits.append(f'×{c["count"]}')
    if c.get('dc') is not None:
        bits.append(('' if bits else '· ') + f'{c["dc"]}&nbsp;{{/CD}}')
        if bits and bits[0].startswith('×'):
            bits.insert(1, '+')
    core = name + ' ' + ' '.join(b for b in bits if b).replace('+ ·', '+')
    return core.strip() + effect_html(c.get('effect') or {}, mats)


def salvage_html(item: dict, mats: dict) -> str:
    """Разбор: альтернативы через «или», компоненты внутри варианта — через «+»."""
    variants = item.get('salv') or item.get('salvOptions') or []
    if variants and isinstance(variants[0], dict):      # плоский список компонент
        variants = [variants]
    if not variants:
        return '<span class="junk-none">—</span>'
    out = [' + '.join(comp_html(c, mats) for c in variant) for variant in variants]
    return ' <span class="junk-or">или</span> '.join(out)


def main() -> None:
    src = REPO / 'scripts' / 'scrap-source.json'
    if not src.is_file():
        sys.exit(f'нет {src} — задайте F2D20_REPO')
    data = json.loads(src.read_text(encoding='utf-8'))
    mats = {m['key']: m for m in data['materials']}
    tables = data['tables']

    blocks = []
    total = 0
    for key, face, title in ORDER:
        tbl = tables.get(key)
        if not tbl:
            continue
        rows = []
        for f in tbl['faces']:
            it = f.get('item')
            if not it:
                continue
            total += 1
            rows.append(
                f'<tr id="junk_{esc(it["key"])}">'
                f'<td class="junk-face" data-th="d20">{esc(f["f"])}</td>'
                f'<td class="junk-name" data-th="Предмет">{esc(it["ru"])}</td>'
                f'<td class="junk-cost" data-th="Цена">{esc(it["c"])}</td>'
                f'<td class="junk-weight" data-th="Вес">{weight(it["w"])}</td>'
                f'<td class="junk-salv" data-th="Разбор">{salvage_html(it, mats)}</td>'
                f'</tr>'
            )
        blocks.append(
            f'<section class="junk-block" id="junk-table-{esc(key)}">'
            f'<h3 class="junk-block__title">{esc(title)} <span class="junk-block__face">d20: {esc(face)}</span></h3>'
            f'<div class="tbl-scroll"><table class="amod bt-able junk-table">'
            f'<colgroup><col class="junk-col-face"><col><col class="junk-col-num"><col class="junk-col-num"><col></colgroup>'
            f'<thead><tr>'
            f'<th>d20</th><th>Предмет</th><th>Цена</th><th>Вес</th><th>Разбор</th>'
            f'</tr></thead><tbody>' + ''.join(rows) + '</tbody></table></div></section>'
        )

    htmlout = (
        '<div class="junk">'
        '<p class="junk-lead">Хлам не хранится поштучно: при обыске выпадает по броску d20. '
        'Разбор показывает, что можно из него добыть и сколько успехов {/CD} для этого нужно. '
        'Вес указан как в книге — «менее 1» означает меньше единицы.</p>'
        '<div class="junk-grid">' + ''.join(blocks) + '</div>'
        '</div>'
    )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'hlam.html').write_text(htmlout, encoding='utf-8')
    print(f'таблиц: {len(blocks)} · позиций: {total} · файл: {OUT / "hlam.html"} '
          f'({(OUT / "hlam.html").stat().st_size} Б)')


if __name__ == '__main__':
    main()
