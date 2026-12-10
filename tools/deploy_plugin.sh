#!/usr/bin/env bash
# deploy_plugin.sh — выложить плагин plg_content_f2d20 на сайт и включить его.
#   ./tools/deploy_plugin.sh          # залить + зарегистрировать + сбросить кэш
#   ./tools/deploy_plugin.sh --off    # выключить плагин (страницы вернутся к токенам)
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
SITE_ROOT=/home/c54016/fallout2d20.na4u.ru/www
S="$HERE/tools/server.sh"

if [ "${1:-}" = "--off" ]; then
  "$S" sql "UPDATE jos_extensions SET enabled=0 WHERE element='f2d20' AND folder='content'"
  "$S" ssh "find $SITE_ROOT/cache -name '*.php' -delete; echo выключен"
  exit 0
fi

if [ ! -s "$HERE/plugins-src/f2d20/catalog-keys.json" ]; then
  echo "нет plugins-src/f2d20/catalog-keys.json — соберите индекс:"
  echo "  python3 tools/build_catalog_index.py"
  exit 1
fi
(cd "$HERE/plugins-src" && tar czf /tmp/f2d20-plugin.tar.gz f2d20)
"$S" put /tmp/f2d20-plugin.tar.gz /tmp/f2d20-plugin.tar.gz >/dev/null
"$S" ssh "cd $SITE_ROOT && mkdir -p plugins/content && tar xzf /tmp/f2d20-plugin.tar.gz -C plugins/content && php -l plugins/content/f2d20/f2d20.php && find $SITE_ROOT/cache -name '*.php' -delete; echo файлы на месте"
"$S" sql "INSERT INTO jos_extensions (name, type, element, folder, client_id, enabled, access, protected, locked, manifest_cache, params, custom_data, ordering, state)
  SELECT 'plg_content_f2d20', 'plugin', 'f2d20', 'content', 0, 1, 1, 0, 0, '', '{}', '', (SELECT MAX(e2.ordering)+1 FROM jos_extensions e2 WHERE e2.folder='content' AND e2.type='plugin'), 0 FROM DUAL
  WHERE NOT EXISTS (SELECT 1 FROM jos_extensions e3 WHERE e3.element='f2d20' AND e3.folder='content' AND e3.type='plugin')" >/dev/null
"$S" sql "UPDATE jos_extensions SET enabled=1 WHERE element='f2d20' AND folder='content'" >/dev/null
echo "плагин включён"
