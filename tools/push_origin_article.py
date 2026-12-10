#!/usr/bin/env python3
"""
push_origin_article.py — публикация собранной статьи происхождения на сайт.

Берёт out/origins/<alias>.html (фрагмент от build_origin_article.py), оборачивает
его в <div class="catalog origins-article"><div class="container"> … </div></div>
(без обёртки не работают каталожная сетка и скоупленные правила) и кладёт в
существующую статью по её id через Joomla Web Services API (PATCH).

Вместе с текстом в статью вкладывается блок <style> с assets/origins-article.css —
временная мера, пока файл не перенесён в custom.css шаблона (после переноса
блок из статей убирается флагом --no-style).

Запуск:
  python3 tools/push_origin_article.py minitmen            # одна статья
  python3 tools/push_origin_article.py bos dikar nkr minitmen
  python3 tools/push_origin_article.py --all
  python3 tools/push_origin_article.py --all --no-style
"""
import json
import re
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'make_pages'))
sys.path.insert(0, str(ROOT / 'tools'))

from joomla_api import JoomlaAPI                    # noqa: E402
import build_origin_article as B                    # noqa: E402


def _cred(key: str, default: str = '') -> str:
    """Значение из окружения, иначе из ~/.secrets/joomla.env (файл вне репозитория)."""
    if os.environ.get(key):
        return os.environ[key]
    f = Path.home() / '.secrets' / 'joomla.env'
    if f.is_file():
        for line in f.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if line.startswith(key + '='):
                return line.split('=', 1)[1].strip().strip('"\'')
    return default


SITE = _cred('JOOMLA_SITE', 'https://www.fallout-2d20.ru')
TOKEN = _cred('JOOMLA_TOKEN')     # токен в коде не храним: только env или ~/.secrets/joomla.env
CATID = 27
# id статей на сайте (по ним и правим; текст статьи — наш фрагмент)
IDS = {'bos': 334, 'dikar': 341, 'nkr': 206, 'minitmen': 344, 'atom': 342, 'vault': 337, 'gul': 335, 'sm': 336, 'ten': 343, 'handy': 338, 'vyzhivshij': 333, 'robomozg': 345, 'oskolok': 346, 'protektron': 209, 'treefamilies': 520, 'shturmotron': 339, 'izgoj': 340}


def publish_html(spec, with_style=True):
    alias = spec['alias']
    frag = (ROOT / 'out' / 'origins' / (alias + '.html')).read_text(encoding='utf-8')
    css = (ROOT / 'assets' / 'origins-article.css').read_text(encoding='utf-8')
    style = '<style>\n%s\n</style>\n' % css if with_style else ''
    # свой H1 на сайте не нужен: Joomla/Helix показывает заголовок материала
    frag = re.sub(r'^<h1 class="page-title">.*?</h1>\s*', '', frag, flags=re.S)
    # портрет: в превью он вставлялся при рендере, на сайте — в самой статье
    frag = frag.replace(
        '<div class="row orig-hero">',
        '<div class="row orig-hero">\n  <div class="col-md-6 hero-img">'
        '<img src="/%s" alt="%s"></div>' % (spec['portrait'], spec['origin'].title()), 1)
    return ('<div class="catalog origins-article"><div class="container">\n%s%s\n</div></div>'
            % (style, frag))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    with_style = '--no-style' not in sys.argv
    keys = list(B.ARTICLES) if ('--all' in sys.argv or not args) else args

    api = JoomlaAPI(SITE, TOKEN)
    for key in keys:
        spec = B.ARTICLES[key]
        art_id = IDS[key]
        html = publish_html(spec, with_style)
        # ВАЖНО: PATCH с полем 'articletext' этот сайт молча игнорирует —
        # текст принимается только через 'introtext' (проверено на живой статье)
        api.update_article(art_id, {
            'title': spec['title'],
            'alias': spec['alias'],
            'introtext': html,
            'fulltext': '',
            'catid': CATID,
            'state': 1,
            'language': '*',
        })
        print('✅ %-9s id=%-4d %7d Б  https://fallout2d20.na4u.ru/origins/%s'
              % (key, art_id, len(html.encode()), spec['alias']))


if __name__ == '__main__':
    main()
