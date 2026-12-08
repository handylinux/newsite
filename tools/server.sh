#!/usr/bin/env bash
# server.sh — доступ к серверу сайта по SSH-ключу.
#   ./tools/server.sh ssh 'команда'
#   ./tools/server.sh sql 'SELECT ...'
#   ./tools/server.sh put <локальный файл> <путь на сервере>
#   ./tools/server.sh get <путь на сервере> <локальный файл>
#   ./tools/server.sh css        — дописать хвост origins-article.css в custom.css (с бэкапом)
set -euo pipefail

SSH_KEY=${SSH_KEY:-$HOME/.ssh/deploy_ed25519}
SSH_USER=${SSH_USER:-c54016}
SSH_HOST=${SSH_HOST:-91.201.52.233}
SITE_ROOT=${SITE_ROOT:-/home/c54016/fallout2d20.na4u.ru/www}
CSS="$SITE_ROOT/templates/shaper_helixultimate/css/custom.css"
SSH=(ssh -i "$SSH_KEY" -o BatchMode=yes -o StrictHostKeyChecking=no "$SSH_USER@$SSH_HOST")
HERE="$(cd "$(dirname "$0")/.." && pwd)"

case "${1:-}" in
  ssh) shift; "${SSH[@]}" "$*" ;;
  sql)
    shift
    scp -q -i "$SSH_KEY" -o StrictHostKeyChecking=no "$HERE/tools/_q.php" "$SSH_USER@$SSH_HOST:/tmp/_q.php"
    "${SSH[@]}" "php /tmp/_q.php $(printf '%q' "$1") $(printf '%q' "$SITE_ROOT")" ;;
  sqlold)
    # тот же помощник, но по базе СТАРОГО сайта (fallout-2d20.ru, он выключен, но данные на месте)
    shift
    scp -q -i "$SSH_KEY" -o StrictHostKeyChecking=no "$HERE/tools/_q.php" "$SSH_USER@$SSH_HOST:/tmp/_q.php"
    "${SSH[@]}" "php /tmp/_q.php $(printf '%q' "$1") /home/c54016/fallout-2d20.ru/www" ;;
  put)  shift; scp -q -i "$SSH_KEY" -o StrictHostKeyChecking=no "$1" "$SSH_USER@$SSH_HOST:$2"; echo "залито: $2" ;;
  get)  shift; scp -q -i "$SSH_KEY" -o StrictHostKeyChecking=no "$SSH_USER@$SSH_HOST:$1" "$2"; echo "скачано: $2" ;;
  css)
    scp -q -i "$SSH_KEY" -o StrictHostKeyChecking=no "$HERE/assets/origins-article.css" "$SSH_USER@$SSH_HOST:/tmp/origins-article.css"
    "${SSH[@]}" "set -e; cp -p $CSS $CSS.bak-\$(date +%Y%m%d-%H%M%S); wc -c $CSS" ;;
  *) sed -n '2,9p' "$0"; exit 1 ;;
esac
