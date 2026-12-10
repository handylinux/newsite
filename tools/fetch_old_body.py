#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch_old_body.py — тело статьи СО СТАРОГО сайта (fallout-2d20.ru) в HTML.

Зачем: после патча SPPB 5 → 7 старый сайт снова рендерит страницы конструктора,
и это самый надёжный источник: видны заголовки секций, названия панелей аккордеона
(имена черт и комплектов), таблицы. Именно этого не хватало в дампе jos_content.

Запуск:
  python3 tools/fetch_old_body.py 177 -o /tmp/body-177.html     # Выживший
  python3 tools/fetch_old_body.py 185 -o /tmp/body-185.html     # Штурмотрон
"""
import argparse
import subprocess
import sys
from pathlib import Path

from bs4 import BeautifulSoup

OLD = 'https://www.fallout-2d20.ru'


def fetch(art_id, catid=22):
    url = ('%s/index.php?option=com_content&view=article&id=%d&catid=%d' % (OLD, art_id, catid))
    out = subprocess.run(['curl', '-sSL', '--max-time', '40', url], capture_output=True, text=True)
    if not out.stdout:
        raise SystemExit('пустой ответ: %s' % url)
    soup = BeautifulSoup(out.stdout, 'lxml')
    box = soup.find(id='sp-page-builder') or soup.find(class_='sp-page-builder')
    if not box:
        raise SystemExit('не нашёл страницу конструктора: %s' % url)
    return str(box)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('article_id', type=int)
    ap.add_argument('--catid', type=int, default=22)
    ap.add_argument('-o', '--out')
    args = ap.parse_args()

    html_ = fetch(args.article_id, args.catid)
    if args.out:
        Path(args.out).write_text(html_, encoding='utf-8')
        print('id=%d → %s (%d Б, панелей %d)' % (args.article_id, args.out, len(html_), html_.count('sppb-panel-group')))
    else:
        sys.stdout.write(html_)


if __name__ == '__main__':
    main()
