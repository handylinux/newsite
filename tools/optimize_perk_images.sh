#!/bin/bash
# optimize_perk_images.sh — облегчить картинки перков (images/perks/images, 5.5 МБ).
# В карточке перка изображение показывается ~128×148 px, а в файлах бывает 478×200
# и до 71 КБ. Уменьшаем до 256 px по длинной стороне + pngquant (альфа сохраняется).
# Имена файлов не меняются; оригиналы — в images/_orig_backup/perks/.
#   bash tools/optimize_perk_images.sh <site_root> [--dry]
set -u
ROOT=${1:?usage: optimize_perk_images.sh <site_root> [--dry]}
DRY=${2:-}
SRC="$ROOT/images/perks/images"
BK="$ROOT/images/_orig_backup/perks/images"
mkdir -p "$BK"

before=0; after=0; n=0
for f in "$SRC"/*.png; do
  [ -f "$f" ] || continue
  sz=$(stat -c%s "$f"); before=$((before+sz))
  if [ -n "$DRY" ]; then continue; fi
  base=$(basename "$f")
  [ -f "$BK/$base" ] || cp -p "$f" "$BK/$base"
  convert "$f" -resize 256x256\> -strip "/tmp/perk.png" 2>/dev/null
  if pngquant --nofs --quality=70-92 --force --output "/tmp/perk.q.png" "/tmp/perk.png" 2>/dev/null \
     && [ "$(stat -c%s /tmp/perk.q.png)" -lt "$sz" ]; then
    mv "/tmp/perk.q.png" "$f"
  else
    [ "$(stat -c%s /tmp/perk.png)" -lt "$sz" ] && mv "/tmp/perk.png" "$f"
  fi
  after=$((after+$(stat -c%s "$f"))); n=$((n+1))
done
if [ -n "$DRY" ]; then echo "(dry) картинок перков: $(ls "$SRC"/*.png | wc -l), всего $((before/1024)) КБ"; exit 0; fi
awk -v n="$n" -v a="$before" -v b="$after" 'BEGIN{printf "пережато: %d | %.0f КБ → %.0f КБ (экономия %d%%)\n", n, a/1024, b/1024, (a-b)*100/a}'
