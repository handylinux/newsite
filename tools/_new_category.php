<?php
// _new_category.php <json> [site_root]
// Создать категорию материалов по alias (идемпотентно) + перенести в неё статьи.
// JSON: {"title":"Правила игры","alias":"pravila-igry-razdel","parent_id":1,
//        "move":[203,204,205,212,560,561,562,563]}
chdir($argv[2] ?? '/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$C = new JConfig();
$m = new mysqli($C->host, $C->user, $C->password, $C->db);
$m->set_charset('utf8mb4');
$p = $C->dbprefix;
$j = json_decode(file_get_contents($argv[1]), true);
$title  = $m->real_escape_string($j['title']);
$alias  = $m->real_escape_string($j['alias']);
$parent = (int)($j['parent_id'] ?? 1);

$r = $m->query("SELECT id FROM {$p}categories WHERE alias='$alias' AND parent_id=$parent LIMIT 1");
$catid = ($r && $row = $r->fetch_row()) ? (int)$row[0] : 0;

if (!$catid) {
    // правая граница родителя: новый узел вкладываем последним
    $pr = $m->query("SELECT rgt, level FROM {$p}categories WHERE id=$parent")->fetch_row();
    if (!$pr) { fwrite(STDERR, "нет родителя $parent\n"); exit(1); }
    [$rgt, $plevel] = [(int)$pr[0], (int)$pr[1]];
    $m->query("UPDATE {$p}categories SET rgt = rgt + 2 WHERE rgt >= $rgt");
    $m->query("UPDATE {$p}categories SET lft = lft + 2 WHERE lft > $rgt");
    $lft = $rgt;
    $m->query("INSERT INTO {$p}categories
        (asset_id, parent_id, lft, rgt, level, path, extension, title, alias, note, description,
         published, checked_out, checked_out_time, access, params, metadata, created_user_id,
         created_time, modified_user_id, modified_time, hits, language, version)
        VALUES (0, $parent, $lft, ".($lft + 1).", ".($plevel + 1).", '$alias', 'com_content',
                '$title', '$alias', '', '', 1, NULL, NULL, 1,
                '{\"category_layout\":\"\",\"image_alt\":\"\"}', '{\"author\":\"\",\"robots\":\"\"}',
                0, UTC_TIMESTAMP(), 0, UTC_TIMESTAMP(), 0, '*', 1)");
    if ($m->error) { fwrite(STDERR, "SQL: " . $m->error . "\n"); exit(1); }
    $catid = $m->insert_id;

    // asset: com_content.category.<id> внутри com_content
    $a = $m->query("SELECT id, rgt, level FROM {$p}assets WHERE name='com_content'")->fetch_row();
    if ($a) {
        [$aid, $argt, $alevel] = [(int)$a[0], (int)$a[1], (int)$a[2]];
        $m->query("UPDATE {$p}assets SET lft = lft + 2 WHERE lft >= $argt");
        $m->query("UPDATE {$p}assets SET rgt = rgt + 2 WHERE rgt >= $argt");
        $m->query("INSERT INTO {$p}assets (parent_id, lft, rgt, level, name, title, rules)
                   VALUES ($aid, $argt, ".($argt + 1).", ".($alevel + 1).",
                           'com_content.category.$catid', '$title', '{}')");
        $m->query("UPDATE {$p}categories SET asset_id = " . $m->insert_id . " WHERE id=$catid");
    }
    echo "категория создана: id=$catid\n";
} else {
    echo "категория уже есть: id=$catid\n";
}

if (!empty($j['move'])) {
    $ids = implode(',', array_map('intval', $j['move']));
    $m->query("UPDATE {$p}content SET catid=$catid, modified=UTC_TIMESTAMP() WHERE id IN ($ids)");
    echo "перенесено статей: " . $m->affected_rows . "\n";
}

$root = trim(shell_exec('pwd'));
shell_exec("find $root/cache -name '*.php' -delete 2>/dev/null");
echo "кэш сброшен\n";
