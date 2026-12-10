#!/usr/bin/env bash
# sync_art_line_css.sh — положить assets/art-line.css в custom.css отдельным блоком с маркером.
# Повторный запуск заменяет блок, а не дописывает второй. Старый custom.css — в .bak.
# Блок всегда встаёт в конец custom.css (после правил/шапки/происхождений).
set -euo pipefail
KEY=${SSH_KEY:-$HOME/.ssh/deploy_ed25519}
HERE="$(cd "$(dirname "$0")/.." && pwd)"
CSS=/home/c54016/fallout2d20.na4u.ru/www/templates/shaper_helixultimate/css/custom.css
scp -q -i "$KEY" -o StrictHostKeyChecking=no "$HERE/assets/art-line.css" c54016@91.201.52.233:/tmp/art-line.css
ssh -i "$KEY" -o StrictHostKeyChecking=no c54016@91.201.52.233 "CSS=$CSS bash -s" <<'EOF'
set -e
cp -p "$CSS" "$CSS.bak-$(date +%Y%m%d-%H%M%S)"
php -r '
$css = $argv[1];
$f = file_get_contents($css);
$a = "/* ================= ЛИНИИ В ТЕКСТЕ (art-line.css) ================= */";
$new = file_get_contents("/tmp/art-line.css");
$i = strpos($f, $a);
if ($i === false) {
    $f = rtrim($f) . "\n\n" . $new . "\n";
    echo "блок добавлен в конец\n";
} else {
    $j = strpos($f, "/* =================", $i + strlen($a));
    $tail = ($j === false) ? "" : substr($f, $j);
    $f = substr($f, 0, $i) . $new . ($tail === "" ? "" : "\n" . $tail);
    echo "блок заменён\n";
}
file_put_contents($css, $f);
echo "custom.css: ", filesize($css), " байт\n";' "$CSS"
cd /home/c54016/fallout2d20.na4u.ru/www && rm -rf cache/* && echo cache-cleared
EOF
