#!/usr/bin/env python3
"""
build_rules_articles.py — те же четыре страницы раздела «Правила игры», но обычными
материалами com_content (без SP Page Builder).

Контент берётся из `tools/build_rules_pages.py` (словарь PAGES) — текст один и тот же,
меняется только обёртка: SPPB-коробки → семантический HTML статьи.

  python3 tools/build_rules_articles.py            # собрать JSON для tools/_new_article.php
  python3 tools/build_rules_articles.py --html navyki   # посмотреть HTML страницы

Публикация: JSON кладётся в out/rules/articles/<alias>.json, затем на сервере
`php /tmp/_new_article.php /tmp/<alias>.json` (идемпотентно по alias + catid).
"""
import argparse
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
OUT = HERE / 'out' / 'rules' / 'articles'
CATID = 17  # «Игровые фракции» — там же, где остальные статьи раздела правил


def load_pages():
    spec = importlib.util.spec_from_file_location('rules', HERE / 'tools' / 'build_rules_pages.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.PAGES


def render(blocks, lead_class='rules-lead'):
    out = []
    for kind, val in blocks:
        if kind == 'intro':
            out.append(val.replace('<p>', f'<p class="{lead_class}">', 1))
        elif kind == 'title':
            out.append(f'<h2>{val}</h2>')
        elif kind == 'body':
            for k, v in val:
                if k == 'h4':
                    out.append(f'<h3>{v}</h3>')
                else:
                    out.append(v)
        else:
            raise ValueError(kind)
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--html')
    args = ap.parse_args()
    pages = load_pages()
    if args.html:
        print(render(pages[args.html]['blocks']))
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for alias, spec in pages.items():
        html = render(spec['blocks'])
        data = {'title': spec['title'], 'alias': alias, 'catid': CATID, 'body': html}
        path = OUT / f'{alias}.json'
        path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        print(f'{alias}: {len(html)} симв. HTML → {path.relative_to(HERE)}')


if __name__ == '__main__':
    main()
