#!/usr/bin/env bash
# preview_up.sh — поднять превью с нуля.
#
# Песочница не сохраняет `out/`, `images/` и `node_modules`: после перезапуска
# превью приходится собирать заново. Скрипт делает это одной командой:
# bootstrap в out/vendor, картинки из art-local, страницы, сервер на 8123.
#
#   tools/preview_up.sh              # собрать и поднять сервер
#   tools/preview_up.sh --no-serve   # только собрать
set -euo pipefail
cd "$(dirname "$0")/.."

PORT="${PORT:-8123}"
SERVE=1
[ "${1:-}" = "--no-serve" ] && SERVE=0

# 1. bootstrap: страницы превью ссылаются на out/vendor/bootstrap.min.css
if [ ! -s out/vendor/bootstrap.min.css ]; then
  echo "→ bootstrap 5.3.3"
  mkdir -p out/vendor
  tmp=$(mktemp -d)
  ( cd "$tmp" && npm pack bootstrap@5.3.3 --silent >/dev/null &&
    tar -xzf bootstrap-5.3.3.tgz package/dist/css/bootstrap.min.css )
  cp "$tmp/package/dist/css/bootstrap.min.css" out/vendor/bootstrap.min.css
  rm -rf "$tmp"
fi

# 2. картинки: art-local — единственный источник, который лежит в git
if compgen -G "art-local/*.webp" >/dev/null || compgen -G "art-local/*.png" >/dev/null; then
  python3 - "$@" <<'PY'
import json, shutil, sys
from pathlib import Path

root = Path('.')
drinks = {i['alias'] for i in json.loads(
    (root / 'overrides' / 'drinks.json').read_text(encoding='utf-8'))['items']}
moved = 0
for src in sorted((root / 'art-local').iterdir()):
    if src.suffix.lower() not in ('.webp', '.png'):
        continue
    section = 'drinks' if src.stem in drinks else 'chems'
    dst = root / 'images' / section / src.name
    if dst.exists() and dst.stat().st_size == src.stat().st_size:
        continue
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    moved += 1
    print('  %s → %s' % (src.name, dst))
print('→ картинок разложено: %d' % moved)
PY
fi

# 3. страницы превью
echo "→ страницы напитков"
python3 tools/build_drinks.py | tail -3
echo "→ готовый арт"
python3 tools/art_results.py

# 4. сервер
if [ "$SERVE" = "1" ]; then
  echo "→ превью на 0.0.0.0:$PORT"
  exec python3 tools/preview_server.py --port "$PORT" --host 0.0.0.0
fi
