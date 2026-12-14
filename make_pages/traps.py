"""Подготовка фрагментов Joomla для ловушек из data/traps/settlers-traps.json.

python3 -m make_pages.traps
"""
import json
from pathlib import Path
from .html import build_weapon_article, esc

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / 'data/traps/settlers-traps.json'
DEST = ROOT / 'docs/transfers/traps'


def render_trap(item):
    rows = [('Тип срабатывания', item['trigger']),
            ('Сложность обнаружения', item['difficulty']),
            ('Урон', item['damage']), ('Примечания', item['notes'])]
    # Specific inline overrides avoid changing the shared catalogue CSS or
    # installing a site-wide rule: both columns size themselves to contents.
    table = '<table class="hstat-table" style="width:auto;max-width:100%;table-layout:auto"><tbody>'
    table += ''.join('<tr><th style="width:auto;white-space:normal">%s</th><td style="width:auto">%s</td></tr>' % (esc(a), esc(b)) for a, b in rows)
    table += '</tbody></table>'
    return build_weapon_article(item['name'], '', table, item['description'])


def main():
    items = json.loads(SOURCE.read_text(encoding='utf-8'))
    DEST.mkdir(parents=True, exist_ok=True)
    for item in items:
        (DEST / (item['alias'] + '.html')).write_text(render_trap(item), encoding='utf-8')
    print('Подготовлено карточек:', len(items))


if __name__ == '__main__':
    main()
