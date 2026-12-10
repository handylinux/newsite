#!/usr/bin/env python3
"""
sppb_to_html.py — развернуть JSON-контент SP Page Builder в HTML-тело статьи.

Зачем: у старого сайта (fallout-2d20.ru) тексты статей лежат не в jos_content,
а в jos_sppagebuilder.content — это JSON конструктора. Сайт выключен, отрендерить
нечем, поэтому структуру разворачиваем сами в ту же разметку, которую отдавал
живой конструктор (её и понимает parse_body в build_origin_article.py):

  <div class="sppb-panel-group">
    <div class="sppb-panel">
      <span class="sppb-panel-title">НАЗВАНИЕ</span>
      <div class="sppb-panel-body"> …html аддона… </div>
    </div>
  </div>

Запуск:
  python3 tools/sppb_to_html.py datacache/origin-articles-backup/sppb-old-185.json -o /tmp/body-185.html
"""
import argparse
import json
import re
from pathlib import Path


def children_map(sections):
    kids = {}
    for sec in sections:
        pa = sec.get('parent_addon')
        if pa:
            kids.setdefault(pa, []).append(sec)
    for v in kids.values():
        v.sort(key=lambda s: s.get('index', 0))
    return kids


def addon_html(addon):
    st = addon.get('settings') or {}
    name = addon.get('name')
    if name in ('text_block', 'text'):
        return st.get('text') or ''
    if name == 'heading':
        tag = st.get('heading_selector') or 'h2'
        return '<%s>%s</%s>' % (tag, st.get('title') or '', tag)
    if name == 'empty_space':
        return ''
    return ''


def panel_title(sec):
    """Заголовок панели — первый h1–h6 внутри её html (в конструкторе так и было)."""
    for col in sec.get('columns') or []:
        for addon in col.get('addons') or []:
            html_ = addon_html(addon)
            m = re.search(r'<h[1-6][^>]*>(.*?)</h[1-6]>', html_, re.S)
            if m:
                return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', m.group(1))).strip()
    return ''


def panel_body(sec):
    parts = []
    for col in sec.get('columns') or []:
        for addon in col.get('addons') or []:
            parts.append(addon_html(addon))
    return '\n'.join(p for p in parts if p)


def convert(sections):
    kids = children_map(sections)
    out = []
    for sec in sections:
        if sec.get('parent_addon'):
            continue                      # это содержимое панели аккордеона, не отдельная секция
        for col in sec.get('columns') or []:
            for addon in col.get('addons') or []:
                name = addon.get('name')
                if name == 'accordion':
                    out.append('<div class="sppb-panel-group">')
                    for child in kids.get(addon['id'], []):
                        out.append('  <div class="sppb-panel">')
                        out.append('    <span class="sppb-panel-title">%s</span>' % panel_title(child))
                        out.append('    <div class="sppb-panel-body">%s</div>' % panel_body(child))
                        out.append('  </div>')
                    out.append('</div>')
                else:
                    html_ = addon_html(addon)
                    if html_:
                        out.append(html_)
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('json_file')
    ap.add_argument('-o', '--out')
    args = ap.parse_args()

    data = json.loads(Path(args.json_file).read_text(encoding='utf-8'))
    html_ = convert(data)
    if args.out:
        Path(args.out).write_text(html_, encoding='utf-8')
        print('%s → %s (%d Б)' % (args.json_file, args.out, len(html_)))
    else:
        print(html_)


if __name__ == '__main__':
    main()
