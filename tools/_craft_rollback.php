<?php
/**
 * _craft_rollback.php — снять раздел «Крафт» с сайта (обратная операция к _craft_publish.php).
 *
 *   php _craft_rollback.php <site_root> [--apply]
 *
 * Удаляет: пункты меню menutype=mainmenu с alias kraft*; статьи в категориях раздела
 * «Крафт» (alias=kraft); сами категории раздела и их asset-записи.
 * После — menu_rebuild.php и сброс кэша. Статьи каталога (Еда, Напитки, Препараты)
 * не затрагиваются: у них другие категории.
 */
$root  = rtrim($argv[1] ?? '', '/');
$apply = in_array('--apply', $argv, true);
if (!$root || !is_file($root . '/configuration.php')) {
    fwrite(STDERR, "usage: php _craft_rollback.php <site_root> [--apply]\n");
    exit(1);
}
require $root . '/configuration.php';
$C = new JConfig();
$m = new mysqli($C->host, $C->user, $C->password, $C->db);
if ($m->connect_error) { fwrite(STDERR, 'БД: ' . $m->connect_error . "\n"); exit(1); }
$m->set_charset('utf8mb4');
$p = $C->dbprefix;

$kraft = $m->query("SELECT id FROM {$p}categories
                    WHERE alias='kraft' AND extension='com_content' LIMIT 1")->fetch_row();
if (!$kraft) { echo "раздела «Крафт» нет — нечего снимать\n"; exit(0); }
$kid = (int) $kraft[0];

$cats = [$kid];
$r = $m->query("SELECT id FROM {$p}categories WHERE parent_id=$kid");
while ($row = $r->fetch_row()) { $cats[] = (int) $row[0]; }
$in = implode(',', $cats);

$art = $m->query("SELECT id FROM {$p}content WHERE catid IN ($in)");
$artIds = [];
while ($row = $art->fetch_row()) { $artIds[] = (int) $row[0]; }
$artIn = $artIds ? implode(',', $artIds) : '0';

$menu = $m->query("SELECT id FROM {$p}menu WHERE menutype='mainmenu' AND alias LIKE 'kraft%'");
$menuIds = [];
while ($row = $menu->fetch_row()) { $menuIds[] = (int) $row[0]; }
$menuIn = $menuIds ? implode(',', $menuIds) : '0';

echo "категории: $in\nстатей: " . count($artIds) . "\nпунктов меню: " . count($menuIds) . "\n";
if (!$apply) { echo "(dry) ничего не удалено\n"; exit(0); }

$m->query("DELETE FROM {$p}menu WHERE id IN ($menuIn)");
$m->query("DELETE FROM {$p}contentitem_tag_map WHERE type_alias='com_content.article' AND content_item_id IN ($artIn)");
$m->query("DELETE FROM {$p}content WHERE id IN ($artIn)");
$m->query("DELETE FROM {$p}assets WHERE name IN (" .
          ($artIds ? implode(',', array_map(fn($i) => "'com_content.article.$i'", $artIds)) . ',' : '') .
          implode(',', array_map(fn($i) => "'com_content.category.$i'", $cats)) . ")");
$m->query("DELETE FROM {$p}categories WHERE id IN ($in)");
echo "удалено\n";
foreach (glob($root . '/cache/*', GLOB_ONLYDIR) ?: [] as $d) {
    array_map('unlink', glob($d . '/*.{php,js,css,html}', GLOB_BRACE) ?: []);
}
echo "кэш сброшен; дальше: php tools/menu_rebuild.php $root\n";
