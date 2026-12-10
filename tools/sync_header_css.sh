#!/usr/bin/env bash
# sync_header_css.sh — положить assets/header-hero.css в custom.css отдельным блоком.
# Блок ограничен маркерами «ШАПКА-БАННЕР» … «/ШАПКА-БАННЕР»: повторный запуск
# заменяет блок целиком, а не дописывает второй. Старый custom.css — в .bak.
set -euo pipefail
KEY=${SSH_KEY:-$HOME/.ssh/deploy_ed25519}
HERE="$(cd "$(dirname "$0")/.." && pwd)"
CSS=/home/c54016/fallout2d20.na4u.ru/www/templates/shaper_helixultimate/css/custom.css
scp -q -i "$KEY" -o StrictHostKeyChecking=no "$HERE/assets/header-hero.css" c54016@91.201.52.233:/tmp/header-hero.css
ssh -i "$KEY" -o StrictHostKeyChecking=no c54016@91.201.52.233 "CSS=$CSS bash -s" <<'EOF'
set -e
cp -p "$CSS" "$CSS.bak-$(date +%Y%m%d-%H%M%S)"
php -r '
$css = $argv[1];
$f   = file_get_contents($css);
$begin = "/* ================= ШАПКА-БАННЕР (header-hero.css) ================= */";
$end   = "/* ================= /ШАПКА-БАННЕР ================= */";
$add   = $begin . "\n" . file_get_contents("/tmp/header-hero.css") . "\n" . $end . "\n";
$i = strpos($f, $begin);
if ($i === false) {
    $f = rtrim($f) . "\n\n" . $add;
    echo "блок добавлен\n";
} else {
    $j = strpos($f, $end, $i);
    $f = substr($f, 0, $i) . $add . ($j === false ? "" : substr($f, $j + strlen($end) + 1));
    echo "блок заменён\n";
}
file_put_contents($css, $f);
echo "custom.css: ", filesize($css), " байт\n";' "$CSS"
cd /home/c54016/fallout2d20.na4u.ru/www && rm -rf cache/* && echo cache-cleared
EOF
