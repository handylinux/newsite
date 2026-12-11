#!/usr/bin/env bash
# sync_vitrina_css.sh — положить assets/vitrina-cols.css в custom.css отдельным блоком с маркером.
# Повторный запуск заменяет блок, а не дописывает второй. Старый custom.css — в .bak.
set -euo pipefail
KEY=${SSH_KEY:-$HOME/.ssh/deploy_ed25519}
HERE="$(cd "$(dirname "$0")/.." && pwd)"
CSS=/home/c54016/fallout2d20.na4u.ru/www/templates/shaper_helixultimate/css/custom.css
scp -q -i "$KEY" -o StrictHostKeyChecking=no "$HERE/assets/vitrina-cols.css" c54016@91.201.52.233:/tmp/vitrina-cols.css
ssh -i "$KEY" -o StrictHostKeyChecking=no c54016@91.201.52.233 "CSS=$CSS bash -s" <<'EOF'
set -e
cp -p "$CSS" "$CSS.bak-$(date +%Y%m%d-%H%M%S)"
php -r '
$css = $argv[1];
$f = file_get_contents($css);
$a = "/* ================= ВИТРИНА: ЧИСЛО СТОЛБЦОВ (vitrina-cols.css) =================";
$new = file_get_contents("/tmp/vitrina-cols.css");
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
