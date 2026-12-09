#!/usr/bin/env python3
"""
sppb_fetch.py — вытащить JSON страницы конструктора из базы СТАРОГО сайта.

Нужен, когда в студии хочется проверить не то, что уже скопировано, а свежую
страницу: скрипт достаёт `content` из jos_sppagebuilder и кладёт его файлом,
который остаётся только вставить в студию (или отдать конвертеру).

  python3 tools/sppb_fetch.py --view-id 239 -o /tmp/home.json
  python3 tools/sppb_fetch.py --list          # что вообще есть
  python3 tools/sppb_fetch.py --view-id 239 --clean   # сразу собрать HTML

Почему кусками: одна страница бывает 100–160 КБ, а SSH-хелпер отдаёт ответ
целиком и обрезает длинные поля. Поэтому тянем base64 по 30 000 символов и
склеиваем на месте.
"""
import argparse
import base64
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SERVER = HERE / 'tools' / 'server.sh'
CHUNK = 30000


def sql(query: str) -> str:
    res = subprocess.run([str(SERVER), 'sqlold', query], capture_output=True, text=True, timeout=180)
    if res.returncode != 0:
        sys.exit('SQL не выполнился: ' + (res.stderr or res.stdout))
    return res.stdout.strip()


def fetch(view_id: int) -> str:
    length = sql(f'SELECT LENGTH(TO_BASE64(content)) FROM jos_sppagebuilder '
                 f'WHERE view_id={view_id} ORDER BY LENGTH(content) DESC LIMIT 1')
    if not length.isdigit():
        sys.exit(f'view_id={view_id}: в jos_sppagebuilder ничего нет')
    total = int(length)
    parts = []
    for off in range(0, total, CHUNK):
        parts.append(sql(f'SELECT SUBSTRING(TO_BASE64(content), {off + 1}, {CHUNK}) '
                         f'FROM jos_sppagebuilder WHERE view_id={view_id} '
                         f'ORDER BY LENGTH(content) DESC LIMIT 1'))
    raw = base64.b64decode(''.join(parts)).decode('utf-8', 'replace')
    if not raw.strip():
        sys.exit(f'view_id={view_id}: поле content пустое')
    return raw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--view-id', type=int)
    ap.add_argument('--list', action='store_true', help='показать страницы, у которых есть конструктор')
    ap.add_argument('-o', '--out')
    ap.add_argument('--clean', action='store_true', help='сразу прогнать через конвертер')
    args = ap.parse_args()

    if args.list:
        print(sql('SELECT view_id, LENGTH(content) len FROM jos_sppagebuilder '
                  'WHERE LENGTH(content) > 200 ORDER BY view_id'))
        return

    if not args.view_id:
        ap.error('нужен --view-id (или --list)')

    raw = fetch(args.view_id)
    out = Path(args.out or f'/tmp/sppb-{args.view_id}.json')
    out.write_text(raw, encoding='utf-8')
    print(f'JSON: {out} ({len(raw.encode()) / 1024:.0f} КБ)')

    if args.clean:
        html = out.with_suffix('.html')
        res = subprocess.run(['node', str(HERE / 'assets' / 'sppb-convert.js'),
                              str(out), '--out', str(html)], text=True)
        if res.returncode != 0:
            sys.exit('конвертер вернул ошибку')
        print(f'HTML: {html}')


if __name__ == '__main__':
    main()
