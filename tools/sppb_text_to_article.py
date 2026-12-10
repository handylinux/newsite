#!/usr/bin/env python3
"""
sppb_text_to_article.py — вытащить текст SPPB-страницы в HTML обычной статьи.

Нужен для перевода раздела «Правила игры» с SP Page Builder на com_content: в SPPB 7
текст коробок лежит в `div.settings.legacy_source.settings.text`, заголовки — в
`el-heading.settings.text`, картинки — в `el-image.settings.image`. Скрипт идёт по
странице сверху вниз и собирает семантический HTML:

  el-heading h3 → <h2>, h4 → <h3>
  el-text / text_block → как есть (из HTML вычищены классы sppb-*)
  el-image → <figure class="rules-fig"><img src="/images/…"></figure>

  python3 tools/sppb_text_to_article.py /tmp/sppb-207.json -o /tmp/art-204.html
  python3 tools/sppb_text_to_article.py /tmp/sppb-208.json --lists   # только списки и ссылки
"""
import argparse
import json
import re
from pathlib import Path


def clean_html(html):
    html = re.sub(r'\sclass="[^"]*sppb[^"]*"', '', html)
    html = re.sub(r'\sdata-[a-z-]+="[^"]*"', '', html)
    html = re.sub(r'<span[^>]*>\s*</span>', '', html)
    return html.strip()


def iter_addons(node):
    """Обход в порядке документа: секции → колонки → аддоны (и вложенные children)."""
    if isinstance(node, dict):
        name = node.get('name')
        if name:
            yield node
        for key in ('columns', 'addons', 'children'):
            sub = node.get(key)
            if isinstance(sub, list):
                for item in sub:
                    yield from iter_addons(item)
    elif isinstance(node, list):
        for item in node:
            yield from iter_addons(item)


def addon_html(a):
    name = a.get('name')
    st = a.get('settings') or {}
    if name == 'el-heading':
        text = clean_html(st.get('text') or '')
        if not text:
            return ''
        tag = st.get('tag') or 'h3'
        level = {'h1': 'h2', 'h2': 'h2', 'h3': 'h2', 'h4': 'h3', 'h5': 'h4'}.get(tag, 'h3')
        return f'<{level}>{text}</{level}>'
    if name == 'el-text':
        return clean_html(st.get('text') or '')
    if name == 'div':
        ls = ((st.get('legacy_source') or {}).get('settings') or {})
        text = ls.get('text') or ''
        if not text:
            return ''
        return clean_html(text)
    if name == 'el-image':
        img = st.get('image') or ''
        if isinstance(img, dict):
            img = img.get('src') or ''
        if not img:
            return ''
        src = '/' + img.lstrip('/')
        return f'<figure class="rules-fig"><img src="{src}" alt=""></figure>'
    return ''


def lists_only(page):
    """Списки ссылок хаба: (текст, href) в порядке появления."""
    out = []
    for a in iter_addons(page):
        st = a.get('settings') or {}
        texts = []
        if a.get('name') == 'el-text':
            texts.append(st.get('text') or '')
        if a.get('name') == 'div':
            texts.append(((st.get('legacy_source') or {}).get('settings') or {}).get('text') or '')
        for t in texts:
            for m in re.finditer(r'<a[^>]+href=\\?"([^"\\]+)\\?"[^>]*>(.*?)</a>', t, re.S):
                out.append((re.sub(r'<[^>]+>', '', m.group(2)).strip(), m.group(1)))
            for m in re.finditer(r'<li>(?!<a)(.*?)</li>', t, re.S):
                out.append((re.sub(r'<[^>]+>', '', m.group(1)).strip(), None))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('json')
    ap.add_argument('-o', '--out')
    ap.add_argument('--lists', action='store_true')
    args = ap.parse_args()
    page = json.loads(Path(args.json).read_text(encoding='utf-8'))
    if args.lists:
        for text, href in lists_only(page):
            if text:
                print(f'{text[:60]:60} {href or "—"}')
        return
    parts = []
    seen = set()
    for a in iter_addons(page):
        html = addon_html(a)
        key = re.sub(r'\s+', ' ', html).strip()
        if html and key not in seen:          # в SPPB 7 текст лежит и в legacy, и в аддоне
            seen.add(key)
            parts.append(html)
    out = '\n'.join(parts)
    out = re.sub(r'\n{3,}', '\n\n', out)
    if args.out:
        Path(args.out).write_text(out, encoding='utf-8')
        print(f'готово: {args.out} ({len(out)} симв.)')
    else:
        print(out)


if __name__ == '__main__':
    main()
