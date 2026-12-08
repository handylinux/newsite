#!/usr/bin/env bash
# sync_css.sh — перезаписать блок origins-article.css внутри custom.css,
# не задевая блоки витрины (origins.css) и back-to-category.
set -euo pipefail
KEY=${SSH_KEY:-$HOME/.ssh/deploy_ed25519}
HERE="$(cd "$(dirname "$0")/.." && pwd)"
CSS=/home/c54016/fallout2d20.na4u.ru/www/templates/shaper_helixultimate/css/custom.css
scp -q -i "$KEY" -o StrictHostKeyChecking=no "$HERE/assets/origins-article.css" c54016@91.201.52.233:/tmp/origins-article.css
ssh -i "$KEY" -o StrictHostKeyChecking=no c54016@91.201.52.233 bash -s <<EOF
set -e
CSS=$CSS
cp -p \$CSS \$CSS.bak-\$(date +%Y%m%d-%H%M%S)
php -r '
\$f=file_get_contents(\$argv[1]);
\$a="/* ================= ПРОИСХОЖДЕНИЯ (origins-article.css) ================= */";
\$b="/* === origins.css — витрина происхождений === */";
\$i=strpos(\$f,\$a); \$j=strpos(\$f,\$b);
if(\$i===false){echo "нет маркера статьи\n";exit(1);}
if(\$j===false||\$j<\$i){echo "нет маркера витрины после статьи\n";exit(1);}
\$new=\$a."\n".file_get_contents("/tmp/origins-article.css")."\n\n";
file_put_contents(\$argv[1], substr(\$f,0,\$i).\$new.substr(\$f,\$j));
echo "origins-article обновлён, ", filesize(\$argv[1]), " байт\n";' "\$CSS"
cd /home/c54016/fallout2d20.na4u.ru/www && rm -rf cache/* && echo cache-cleared
EOF
