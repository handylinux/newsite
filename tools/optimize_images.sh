#!/bin/bash
# optimize_images.sh — пережать «тяжёлые» картинки оформления НА МЕСТЕ (имена файлов
# не меняются, поэтому CSS править не надо). Оригиналы складываются в images/_orig_backup/.
#
#   bash tools/optimize_images.sh <site_root> [--dry]
#
# Что делает:
#   • main-background.jpg (4096 px, 264 КБ) → 1920 px, q82;
#   • плашки меню menu-item-bg-*.png, bg-fon-3.png → pngquant (альфа сохраняется);
#   • CD.png (680 px, 35 КБ, показывается ~24 px) → 128 px + pngquant.
set -u
ROOT=${1:?usage: optimize_images.sh <site_root> [--dry]}
DRY=${2:-}
R="$ROOT/images"
BK="$R/_orig_backup"

backup() { # $1 — путь относительно images
  local rel=$1
  mkdir -p "$BK/$(dirname "$rel")"
  [ -f "$BK/$rel" ] || cp -p "$R/$rel" "$BK/$rel"
}

size() { stat -c%s "$1"; }

report() { # $1 — rel, $2 — было (байт)
  local now; now=$(size "$R/$1")
  awk -v f="$1" -v a="$2" -v b="$now" 'BEGIN{printf "  %-46s %6.1f → %5.1f КБ\n", f, a/1024, b/1024}'
}

count=0; saved=0
while IFS= read -r rel; do
  [ -f "$R/$rel" ] || continue
  before=$(size "$R/$rel")
  if [ -n "$DRY" ]; then printf '  (dry) %s (%d КБ)\n' "$rel" $((before/1024)); continue; fi
  backup "$rel"
  case "$rel" in
    *_backup/*) continue ;;
    main-background.jpg)
      convert "$R/$rel" -resize 1920x\> -strip -interlace Plane -quality 82 "/tmp/opt.jpg" && mv "/tmp/opt.jpg" "$R/$rel" ;;
    CD.png)
      convert "$R/$rel" -resize 128x128 -strip "/tmp/opt.png" && pngquant --quality=70-90 --force --output "$R/$rel" "/tmp/opt.png" 2>/dev/null || cp /tmp/opt.png "$R/$rel" ;;
    *)
      pngquant --nofs --quality=70-92 --force --output "$R/$rel.opt.png" "$R/$rel" 2>/dev/null \
        && [ "$(size "$R/$rel.opt.png")" -lt "$before" ] && mv "$R/$rel.opt.png" "$R/$rel" || rm -f "$R/$rel.opt.png" ;;
  esac
  after=$(size "$R/$rel"); saved=$((saved+before-after)); count=$((count+1))
  report "$rel" "$before"
done <<EOF
main-background.jpg
CD.png
2025/03/30/bg-fon-3.png
2025/04/24/menu-item-bg-green.png
2025/04/24/menu-item-bg-green2.png
2025/04/24/menu-item-bg-lblue.png
2025/04/24/menu-item-bg-lblue2.png
2025/04/24/menu-item-bg-lblue-2.png
2025/04/24/menu-item-bg-orange2.png
2025/04/24/menu-item-bg-pink.png
EOF
[ -z "$DRY" ] && echo "пережато файлов: $count | сэкономлено: $((saved/1024)) КБ (оригиналы: images/_orig_backup/)"
exit 0
