#!/usr/bin/env python3
"""
import_art_images.py — заменить картинки оружия артами из репозитория fallout-2d20-site.

Статьи НЕ трогаем: в текстах статей картинка шапки — это `/images/hero/<алиас>.webp`,
а в витрине — `/images/cards/<алиас>.webp`. Поэтому достаточно перезаписать
`/images/weapons/<алиас>.webp` (источник) и пересобрать два превью.

Соответствие «алиас статьи → файл арта» лежит в `datacache/art-map.json`
(собирается один раз; готовые 53 пары + список на выверку в out/art-review.csv).

  python3 tools/import_art_images.py --dry            # отчёт: что и на что заменится
  python3 tools/import_art_images.py --only 44-pistol # один арт
  python3 tools/import_art_images.py --push           # разложить на сервер

Скачивать арты заранее не нужно: чего нет в art-cache/, скрипт возьмёт с raw.githubusercontent.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
import tarfile
import time
import tempfile
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / 'art-cache'
MAP = ROOT / 'datacache' / 'art-map.json'
SITE_ROOT = '/home/c54016/fallout2d20.na4u.ru/www'
# ветка с ПРОЗРАЧНЫМ фоном артов (в arena/a5f04ade он чёрный непрозрачный)
RAW = ('https://raw.githubusercontent.com/handylinux/fallout-2d20-site/'
       'arena%2F266231a4-fallout-2d20-site/art/')

SIZES = [  # (папка, макс. сторона, качество)
    ('images/weapons', 1200, 86),
    ('images/cards', 320, 82),
    ('images/hero', 640, 84),
]


def art_bytes(name: str) -> bytes:
    """PNG арта: art-cache → art-local (свои арты, лежат в git) → raw.githubusercontent."""
    for folder in (CACHE, ROOT / 'art-local'):
        local = folder / name
        if local.is_file():
            return local.read_bytes()
        # свои арты кладём в WebP (art_finalize --local): ищем и его
        alt = local.with_suffix('.webp')
        if alt.is_file():
            return alt.read_bytes()
    with urllib.request.urlopen(RAW + name, timeout=60) as r:
        data = r.read()
    CACHE.mkdir(parents=True, exist_ok=True)
    local.write_bytes(data)
    return data


def make_versions(data: bytes, alias: str) -> dict[str, bytes]:
    """PNG арта → webp нужных размеров (прозрачность сохраняется).

    Если для арта заданы поворот/обрезка в datacache/art-adjust.json —
    они применяются здесь, до уменьшения (см. tools/art_adjust.py).
    """
    im = Image.open(io.BytesIO(data)).convert('RGBA')
    out = {}
    for folder, size, q in SIZES:
        cur = im
        if max(cur.size) > size:
            k = size / max(cur.size)
            cur = cur.resize((round(cur.width * k), round(cur.height * k)), Image.LANCZOS)
        buf = io.BytesIO()
        cur.save(buf, 'WEBP', quality=q, method=6)
        out[f'{folder}/{alias}.webp'] = buf.getvalue()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true', help='только отчёт')
    ap.add_argument('--push', action='store_true', help='разложить на сервер')
    ap.add_argument('--only', help='алиас статьи или файл арта, можно через запятую')
    args = ap.parse_args()

    mapping: dict[str, str] = json.loads(MAP.read_text(encoding='utf-8'))['map']
    only = {x.strip() for x in (args.only or '').split(',') if x.strip()}
    items = [(a, f) for a, f in sorted(mapping.items()) if not only or a in only or f in only]
    if not items:
        print('в datacache/art-map.json нет подходящих пар')
        return 1

    files: dict[str, bytes] = {}
    ok = 0
    for alias, art in items:
        try:
            raw = art_bytes(art)
            try:
                from art_adjust import adjusted          # поворот/обрезка по art-adjust.json
                raw = adjusted(art, raw)
            except Exception:
                pass
            files.update(make_versions(raw, alias))
            ok += 1
        except Exception as e:                     # noqa: BLE001
            print(f'  ! {alias}: {e}')

    total = sum(len(v) for v in files.values())
    print(f'пар: {ok} | файлов к записи: {len(files)} | {total / 1024 / 1024:.1f} МБ')
    for alias, art in items[:5]:
        sizes = [len(files.get(f'{f}/{alias}.webp', b'')) for f, _, _ in SIZES]
        print(f'   {art} → {alias}: ' + ', '.join(f'{s // 1024} КБ' for s in sizes))

    if args.dry or not args.push:
        print('ничего не записано (--dry по умолчанию); для записи добавь --push')
        return 0

    with tempfile.NamedTemporaryFile(suffix='.tar.gz', delete=False) as tmp:
        with tarfile.open(tmp.name, 'w:gz') as tar:
            for rel, data in files.items():
                info = tarfile.TarInfo(rel)
                info.size = len(data)
                info.mtime = int(time.time())      # иначе файлы на сервере с датой 1970
                tar.addfile(info, io.BytesIO(data))
        archive = tmp.name
    subprocess.run(['bash', str(ROOT / 'tools' / 'server.sh'), 'put', archive, '/tmp/art.tar.gz'],
                   check=True)
    subprocess.run(['bash', str(ROOT / 'tools' / 'server.sh'), 'ssh',
                    f'tar -xzf /tmp/art.tar.gz -C {SITE_ROOT} && rm -f /tmp/art.tar.gz '
                    f'&& find {SITE_ROOT}/cache -name "*.php" -delete && echo "разложено и кэш сброшен"'],
                   check=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
