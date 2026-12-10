#!/usr/bin/env python3
"""
push_home_page.py — положить главную страницу материалом и повесить на неё пункт меню.

Что делает:
  1) берёт out/home/home-fragment.html (разметка .home-map, БЕЗ <style> и БЕЗ ссылок);
  2) создаёт/обновляет материал «Главная» (alias glavnaya, категория 2 Uncategorised —
     так на нём не рисуется кнопка «Назад в категорию», она пропускает catid 2/8/22);
  3) переводит пункт меню id=101 (главная сайта) с вида featured на этот материал
     и гасит показ заголовка, даты, автора и категории.

Стили статьи НЕ касаются: они лежат в custom.css (assets/home-page.css).

Запуск:
  python3 tools/push_home_page.py            # опубликовать/обновить
  python3 tools/push_home_page.py --dry      # только показать, что будет сделано
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'make_pages'))

from joomla_api import JoomlaAPI                    # noqa: E402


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
CATID = 2          # Uncategorised: без кнопки «Назад в категорию»
ALIAS = 'glavnaya'
TITLE = 'Главная'
MENU_ID = 101


def main():
    frag = (ROOT / 'out' / 'home' / 'home-fragment.html').read_text(encoding='utf-8').strip()
    assert '<div class="home-map">' in frag, 'фрагмент не тот'
    assert '<style' not in frag and '<a ' not in frag, 'в разметке не должно быть стилей и ссылок'

    api = JoomlaAPI(SITE, TOKEN)
    existing = api.find_article(CATID, ALIAS)
    print('фрагмент: %.1f КБ' % (len(frag.encode()) / 1024))

    if '--dry' in sys.argv:
        print('материал:', 'найден id=%s' % existing['id'] if existing else 'будет создан')
        print('меню id=%d → материал %s' % (MENU_ID, ALIAS))
        return

    attrs = {'title': TITLE, 'alias': ALIAS, 'introtext': frag,
             'catid': CATID, 'state': 1, 'language': '*', 'access': 1}
    if existing:
        art = api.update_article(existing['id'], attrs)
        print('материал обновлён: id=%s' % art['id'])
    else:
        art = api.create_article(attrs)
        print('материал создан: id=%s' % art['id'])

    print('id=%s — дальше пункт меню: python3 tools/set_home_menu.py %s' % (art['id'], art['id']))


if __name__ == '__main__':
    main()
