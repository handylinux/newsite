<?php
/**
 * _new_menu_item.php <title> <alias> <parent_menu_id> <link> <params_json> [--apply]
 * Создаёт пункт меню последним ребёнком parent_menu_id (menutype берётся у родителя).
 */
chdir($argv[6] ?? getenv('SITE_ROOT') ?: '/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$C = new JConfig();
$m = new mysqli($C->host, $C->user, $C->password, $C->db);
$m->set_charset('utf8mb4');
$p = $C->dbprefix;
$title = $argv[1] ?? ''; $alias = $argv[2] ?? ''; $parent = (int)($argv[3] ?? 0);
$link = $argv[4] ?? ''; $params = $argv[5] ?? '{}';
$apply = in_array('--apply', $argv, true);
if (!$title || !$alias || !$parent || !$link) { fwrite(STDERR, "usage: title alias parent link params [--apply]\n"); exit(1); }

$r = $m->query("SELECT * FROM {$p}menu WHERE id=$parent")->fetch_assoc();
if (!$r) { fwrite(STDERR, "нет родителя $parent\n"); exit(1); }
$dup = $m->query("SELECT id FROM {$p}menu WHERE alias='" . $m->real_escape_string($alias) . "' AND menutype='" . $m->real_escape_string($r['menutype']) . "'");
if ($dup && $dup->num_rows) { fwrite(STDERR, "пункт с таким alias уже есть\n"); exit(1); }
$path = $r['path'] . '/' . $alias;
$at = (int)$r['rgt'];
$lvl = (int)$r['level'] + 1;
printf("меню %s, вставляю на lft=%d level=%d path=%s link=%s\n", $r['menutype'], $at, $lvl, $path, $link);
if (!$apply) { echo "сухой прогон\n"; exit(0); }
$m->begin_transaction();
$m->query("UPDATE {$p}menu SET lft = lft + 2 WHERE lft >= $at");
$m->query("UPDATE {$p}menu SET rgt = rgt + 2 WHERE rgt >= $at");
$t = $m->real_escape_string($title); $a = $m->real_escape_string($alias);
$pa = $m->real_escape_string($path); $li = $m->real_escape_string($link);
$pr = $m->real_escape_string($params);
$m->query("INSERT INTO {$p}menu
  (menutype, title, alias, note, path, link, type, published, parent_id, level, component_id,
   checked_out, checked_out_time, browserNav, access, img, template_style_id, params, lft, rgt,
   home, language, client_id)
  VALUES ('" . $m->real_escape_string($r['menutype']) . "', '$t', '$a', '', '$pa', '$li', 'component', 1,
   $parent, $lvl, " . (int)$r['component_id'] . ", NULL, NULL, 0, 1, '', 0, '$pr', $at, " . ($at + 1) . ",
   0, '*', 0)");
$id = $m->insert_id;
$m->commit();
shell_exec('find ' . escapeshellarg(trim(shell_exec('pwd'))) . '/cache -name "*.php" -delete 2>/dev/null');
echo "создан пункт меню id=$id path=$path\n";
