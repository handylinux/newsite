#!/usr/bin/env python3
"""
import_section.py — перенос раздела со старого сайта в новый (обычный HTML, без SPPB).

Берёт JSON, выгруженный с СТАРОГО сайта:
  php /tmp/dump_old_articles.php <old_root> <old_catid> --with-fulltext > datacache/section-<cat>.json

Что делает:
  • склеивает introtext + fulltext (на старом сайте часть текста лежит в fulltext;
    на новом всё уходит в introtext, fulltext очищается — иначе Joomla покажет
    «простыню» под статьёй);
  • переписывает внутренние ссылки старого сайта на новые SEF-адреса
    (datacache/sef-map.json), внешние ссылки оставляет как есть;
  • создаёт материал в целевой категории или обновляет существующий с тем же
    алиасом (title, alias, introtext, created, state=1) через Joomla API.

Запуск:
  python3 tools/import_section.py --src datacache/news-old.json --new-catid 23 --dry
  python3 tools/import_section.py --src datacache/section-14.json --new-catid 16 --push
"""
import argparse
import html
import json
import re
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'datacache' / 'news-old.json'   # переопределяется --src
SEF = ROOT / 'datacache' / 'sef-map.json'
OLDMENU = ROOT / 'datacache' / 'old-menu.json'
OLDCATS = ROOT / 'datacache' / 'old-cats.json'
AMAP = ROOT / 'datacache' / 'articles-map.json'
OUT = ROOT / 'out' / 'news'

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
CATID = 23


class Linker:
    def __init__(self):
        sef = json.loads(SEF.read_text(encoding='utf-8'))
        self.by_alias = sef['by_alias']
        self.by_id = {int(k): v for k, v in sef['by_id'].items()}
        self.old_menu = {int(k): v for k, v in json.loads(OLDMENU.read_text(encoding='utf-8')).items()}
        self.old_cats = json.loads(OLDCATS.read_text(encoding='utf-8'))
        self.cat_paths = {'/' + '/'.join(p.strip('/').split('/')[:-1]) for p in self.by_alias.values()}
        self.missed = []

    def fix(self, href, depth=0):
        h = html.unescape(href or '')
        if not h or h.startswith(('http://', 'https://', 'mailto:', '#', '/')):
            return href
        if 'option=' not in h and 'Itemid=' in h and depth < 3:
            m = re.search(r'Itemid=(\d+)', h)
            node = self.old_menu.get(int(m.group(1))) if m else None
            if node and node.get('link'):
                return self.fix(node['link'], depth + 1)
            self.missed.append(h)
            return None
        m = re.search(r'view=article.*?[?&]id=(\d+)(?::([a-z0-9\-_]+))?', h)
        if m:
            alias = m.group(2)
            if alias and alias in self.by_alias:
                return self.by_alias[alias]
            nid = int(m.group(1))
            if not alias and nid in self.by_id:
                return self.by_id[nid]
            self.missed.append(h)
            return None
        m = re.search(r'view=categor(?:y|ies).*?[?&]id=(\d+)', h)
        if m:
            info = self.old_cats.get(m.group(1))
            if info:
                path = '/' + info['path'].strip('/')
                if path in self.cat_paths:
                    return path
            self.missed.append(h)
            return None
        if 'option=com_content' in h:
            self.missed.append(h)
            return None
        return href


def rewrite(text, linker):
    """Внутренние ссылки старого сайта → новые адреса; цель не найдена — оставляем текст."""
    def repl(m):
        whole, href = m.group(0), m.group(1)
        new = linker.fix(href)
        if new is None:
            return re.sub(r'^<a[^>]*>|</a>$', '', whole)
        return whole.replace(href, new, 1)
    return re.sub(r'<a\b[^>]*href="([^"]+)"[^>]*>.*?</a>', repl, text or '', flags=re.S | re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default=str(SRC))
    ap.add_argument('--new-catid', type=int, default=CATID)
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--push', action='store_true')
    args = ap.parse_args()

    src = json.loads(Path(args.src).read_text(encoding='utf-8'))
    linker = Linker()
    OUT.mkdir(parents=True, exist_ok=True)

    pages = []
    for a in src:
        raw = (a.get('introtext') or '')
        extra = (a.get('fulltext') or '').strip()
        if extra:
            raw = raw.rstrip() + '\n' + extra
        body = rewrite(raw, linker)
        pages.append({
            'title': a['title'].strip(),
            'alias': a['alias'],
            'introtext': body,
            'created': a['created'],
            'old_id': a['id'],
        })

    print('материалов к переносу: %d → категория %d' % (len(pages), args.new_catid))
    if linker.missed:
        print('  ссылок без новой цели: %d' % len(linker.missed))
        for m in linker.missed[:8]:
            print('    ', m[:110])
    for p in pages:
        (OUT / (p['alias'] + '.html')).write_text(p['introtext'], encoding='utf-8')
    print('  пустых текстов: %d' % sum(1 for p in pages if len(re.sub(r'<[^>]+>', '', p['introtext']).strip()) < 40))

    if args.dry or not args.push:
        return

    sys.path.insert(0, str(ROOT / 'make_pages'))
    from joomla_api import JoomlaAPI
    api = JoomlaAPI(SITE, TOKEN)

    # (catid, alias) → id: API не отдаёт catid в списке статей, берём карту из БД
    amap = {}
    if AMAP.exists():
        for r in json.loads(AMAP.read_text(encoding='utf-8')):
            amap[(int(r['catid']), r['alias'])] = int(r['id'])
    else:
        print('  (нет datacache/articles-map.json — существующие материалы не найдены)', file=sys.stderr)
    created, updated, fail = 0, 0, []
    for p in pages:
        attrs = {
            'title': p['title'],
            'alias': p['alias'],
            # ВАЖНО: 'articletext' при PATCH уходит в fulltext (и вылезает «простынёй»
            # под статьёй) — пишем текст явно в introtext, fulltext очищаем.
            'introtext': p['introtext'],
            'fulltext': '',
            'catid': args.new_catid,
            'state': 1,
            'language': '*',
            'created': p['created'],
            'publish_up': p['created'],
        }
        try:
            existing_id = amap.get((args.new_catid, p['alias']))
            if existing_id:
                api.update_article(existing_id, attrs)
                updated += 1
            else:
                api.create_article(attrs)
                created += 1
        except Exception as e:                                   # noqa: BLE001
            fail.append((p['alias'], str(e)[:160]))
    print('создано: %d | обновлено: %d | ошибок: %d' % (created, updated, len(fail)))
    for f in fail[:10]:
        print('  !', f)


if __name__ == '__main__':
    main()
