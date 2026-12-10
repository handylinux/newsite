#!/usr/bin/env python3
"""
crawl_check.py — сплошная проверка нового сайта: все опубликованные материалы и
категории по SEF-адресам.

Что проверяет:
  • код ответа (ждём 200);
  • длину текста статьи (без тегов) — ловим «пустые» страницы;
  • для категорий — число карточек/ссылок на статьи.

Адреса берутся из datacache/sef-map.json (алиас → /категория/алиас, собран из БД),
список опубликованных — из datacache/articles-map.json.

Запуск: python3 tools/crawl_check.py [--json out/crawl.json]
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = 'https://fallout2d20.na4u.ru'


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'crawl_check/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, ''
    except Exception as e:                                      # noqa: BLE001
        return 0, str(e)


def body_text(h):
    i = h.find('com-content-article__body')
    if i < 0:
        i = h.find('sp-component')
    frag = h[i:i + 60000] if i >= 0 else h
    frag = re.sub(r'<script.*?</script>', ' ', frag, flags=re.S | re.I)
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', frag)).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', default='out/crawl.json')
    ap.add_argument('--pool', type=int, default=4, help='параллельных запросов (сервер рвёт при >5)')
    args = ap.parse_args()

    sef = json.loads((ROOT / 'datacache' / 'sef-map.json').read_text(encoding='utf-8'))
    amap = json.loads((ROOT / 'datacache' / 'articles-map.json').read_text(encoding='utf-8'))
    by_id = {int(k): v for k, v in sef['by_id'].items()}

    targets = []
    for a in amap:
        if a['state'] != '1':
            continue
        url = by_id.get(int(a['id']))
        if url:
            targets.append(('article', a['title'], url))
    cats = {}
    for url in sef['by_alias'].values():
        parts = url.strip('/').split('/')
        for i in range(1, len(parts)):
            cats['/' + '/'.join(parts[:i])] = True
    for c in sorted(cats):
        targets.append(('category', '', c))

    def check(t):
        kind, title, url = t
        st, h = fetch(SITE + url)
        # сервер рвёт часть запросов, если их много подряд (status 0) — до трёх подходов
        for attempt in range(2):
            if st == 200 or st not in (0, 429, 502, 503, 504):
                break
            time.sleep(1.5 * (attempt + 1))
            st, h = fetch(SITE + url)
        return (kind, title, url, st, len(body_text(h)), h.count('v-card__title'))

    bad, empty = [], []
    with ThreadPoolExecutor(args.pool) as ex:
        for kind, title, url, st, textlen, cards in ex.map(check, targets):
            if st != 200:
                bad.append((kind, title, url, st))
            elif kind == 'article' and textlen < 120:
                empty.append((title, url, textlen))
            elif kind == 'category' and cards == 0 and textlen < 120:
                empty.append(('категория ' + url, url, textlen))

    print('проверено адресов: %d' % len(targets))
    print('не 200: %d' % len(bad))
    for b in bad[:20]:
        print('   ', b)
    print('подозрительно пустых: %d' % len(empty))
    for e in empty[:30]:
        print('   ', e)

    out = ROOT / args.json
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({'targets': len(targets), 'bad': bad, 'empty': empty},
                              ensure_ascii=False, indent=1), encoding='utf-8')
    print('отчёт:', out)

    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())
