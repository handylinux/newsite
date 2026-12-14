<?php
/**
 * _new_category.php <title> <alias> <parent_id> [--apply]
 * Создаёт категорию com_content последним ребёнком родителя: nested set, asset, кэш.
 */
chdir($argv[4] ?? getenv('SITE_ROOT') ?: '/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$C = new JConfig();
$m = new mysqli($C->host, $C->user, $C->password, $C->db);
$m->set_charset('utf8mb4');
$p = $C->dbprefix;
$title = $argv[1] ?? '';
$alias = $argv[2] ?? '';
$parent = (int)($argv[3] ?? 0);
$apply = in_array('--apply', $argv, true);
if ($title === '' || $alias === '' || !$parent) { fwrite(STDERR, "usage: title alias parent [--apply]\n"); exit(1); }

$r = $m->query("SELECT id, lft, rgt, level, path, asset_id FROM {$p}categories WHERE id=$parent")->fetch_assoc();
if (!$r) { fwrite(STDERR, "нет родителя $parent\n"); exit(1); }
$dup = $m->query("SELECT id FROM {$p}categories WHERE parent_id=$parent AND alias='" . $m->real_escape_string($alias) . "'");
if ($dup && $dup->num_rows) { fwrite(STDERR, "категория с таким alias уже есть\n"); exit(1); }
$path = $r['path'] . '/' . $alias;
$lvl = (int)$r['level'] + 1;
$at = (int)$r['rgt'];
printf("родитель %d (%s), вставляю на lft=%d, level=%d, path=%s\n", $parent, $r['title'] ?? '', $at, $lvl, $path);
if (!$apply) { echo "сухой прогон\n"; exit(0); }

$m->begin_transaction();
$m->query("UPDATE {$p}categories SET lft = lft + 2 WHERE lft >= $at");
$m->query("UPDATE {$p}categories SET rgt = rgt + 2 WHERE rgt >= $at");
$m->query("INSERT INTO {$p}categories
   (asset_id, parent_id, lft, rgt, level, path, extension, title, alias, note, description,
    published, checked_out, checked_out_time, access, params, metadata,
    created_user_id, created_time, modified_user_id, modified_time, hits, language, version)
   VALUES (0, $parent, $at, " . ($at + 1) . ", $lvl, '" . $m->real_escape_string($path) . "',
    'com_content', '" . $m->real_escape_string($title) . "', '" . $m->real_escape_string($alias) . "',
    '', '', 1, NULL, NULL, 1, '{}', '{}', 1, UTC_TIMESTAMP(), 1, UTC_TIMESTAMP(), 0, '*', 1)");
$id = $m->insert_id;

// asset под com_content
$a = $m->query("SELECT id, lft, rgt, level FROM {$p}assets WHERE name='com_content'")->fetch_row();
$argt = (int)$a[2]; $alevel = (int)$a[3];
$rules = $m->query("SELECT rules FROM {$p}assets WHERE name='com_content.category." . (int)$r['id'] . "'");
$rules = ($rr = $rules->fetch_row()) ? $m->real_escape_string($rr[0]) : '{}';
$m->query("UPDATE {$p}assets SET lft = lft + 2 WHERE lft >= $argt");
$m->query("UPDATE {$p}assets SET rgt = rgt + 2 WHERE rgt >= $argt");
$m->query("INSERT INTO {$p}assets (parent_id, lft, rgt, level, name, title, rules)
   VALUES (" . (int)$r['asset_id'] . ", $argt, " . ($argt + 1) . ", " . ($alevel + 1) . ",
           'com_content.category.$id', '" . $m->real_escape_string($title) . "', '$rules')");
$m->query("UPDATE {$p}categories SET asset_id = " . $m->insert_id . " WHERE id=$id");
$m->commit();
shell_exec('find ' . escapeshellarg(trim(shell_exec('pwd'))) . '/cache -name "*.php" -delete 2>/dev/null');
echo "создана категория id=$id path=$path\n";
