#!/usr/bin/env bash
# sync_bestiary_css.sh — положить assets/bestiary.css в custom.css отдельным блоком.
# Повторный запуск заменяет блок по маркеру, а не дописывает второй.
# Старый custom.css — в .bak, кэш Joomla чистится.
set -euo pipefail
KEY=${SSH_KEY:-$HOME/.ssh/deploy_ed25519}
HOST=${SSH_HOST:-91.201.52.233}
USER_=${SSH_USER:-c54016}
HERE="$(cd "$(dirname "$0")/.." && pwd)"
CSS=/home/c54016/fallout2d20.na4u.ru/www/templates/shaper_helixultimate/css/custom.css
scp -q -i "$KEY" -o StrictHostKeyChecking=no "$HERE/assets/bestiary.css" "$USER_@$HOST:/tmp/bestiary.css"
ssh -i "$KEY" -o StrictHostKeyChecking=no "$USER_@$HOST" "CSS=$CSS bash -s" <<'EOF'
set -e
cp -p "$CSS" "$CSS.bak-$(date +%Y%m%d-%H%M%S)"
php -r '
$css = $argv[1];
$f = file_get_contents($css);
$a = "/* ================= БЕСТИАРИЙ: КАРТОЧКА (bestiary.css) ================= */";
$new = file_get_contents("/tmp/bestiary.css");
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
