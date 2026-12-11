<?php
// _tag_category.php <catid> <тег-алиас> [site_root]
// Поставить категории служебный тег витрины (vitrina-2/3/4), создать тег при отсутствии.
chdir($argv[3] ?? '/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$C = new JConfig();
$m = new mysqli($C->host, $C->user, $C->password, $C->db);
if ($m->connect_error) { fwrite(STDERR, 'БД: ' . $m->connect_error . PHP_EOL); exit(1); }
$m->set_charset('utf8mb4');
$p = $C->dbprefix;
$cat = (int) $argv[1];
$alias = $m->real_escape_string($argv[2]);

$r = $m->query("SELECT id FROM {$p}tags WHERE alias='$alias' LIMIT 1");
if ($r && $r->num_rows) {
    $tag = (int) $r->fetch_row()[0];
} else {
    $rootRow = $m->query("SELECT id, rgt FROM {$p}tags WHERE parent_id=0 ORDER BY lft LIMIT 1")->fetch_assoc();
    if (!$rootRow) { fwrite(STDERR, 'нет ROOT-тега' . PHP_EOL); exit(1); }
    $rid = (int) $rootRow['id']; $rgt = (int) $rootRow['rgt'];
    $m->begin_transaction();
    $m->query("UPDATE {$p}tags SET rgt = rgt + 2 WHERE rgt >= $rgt");
    $m->query("UPDATE {$p}tags SET lft = lft + 2 WHERE lft >= $rgt AND id <> $rid");
    $m->query("INSERT INTO {$p}tags (parent_id, lft, rgt, level, path, title, alias, note, description,
        published, checked_out, checked_out_time, access, params, metadesc, metakey, metadata,
        created_user_id, created_time, created_by_alias, modified_user_id, modified_time, images, urls,
        hits, language, version, publish_up, publish_down)
        VALUES (1, $rgt, " . ($rgt + 1) . ", 1, '$alias', '$alias', '$alias',
        'служебный маркер витрины: число столбцов', '', 1, NULL, NULL, 1, '{}', '', '', '{}',
        0, UTC_TIMESTAMP(), '', 0, UTC_TIMESTAMP(), '{}', '{}', 0, '*', 1, NULL, NULL)");
    $m->commit();
    // insert_id после commit() в этом окружении приходит нулём — берём id по алиасу
    $tag = (int) ($m->query("SELECT id FROM {$p}tags WHERE alias='$alias' LIMIT 1")->fetch_row()[0] ?? 0);
    if (!$tag) { fwrite(STDERR, 'тег создан, но id не найден' . PHP_EOL); exit(1); }
    echo "тег $alias создан: id $tag" . PHP_EOL;
}
$m->query("DELETE FROM {$p}contentitem_tag_map WHERE type_alias='com_content.category'
           AND content_item_id=$cat AND tag_id<>$tag");
$m->query("INSERT INTO {$p}contentitem_tag_map (type_alias, core_content_id, content_item_id, tag_id, tag_date, type_id)
           SELECT 'com_content.category', 0, $cat, $tag, UTC_TIMESTAMP(), 0 FROM DUAL
           WHERE NOT EXISTS (SELECT 1 FROM {$p}contentitem_tag_map
                             WHERE type_alias='com_content.category' AND content_item_id=$cat AND tag_id=$tag)");
shell_exec("rm -rf /home/c54016/fallout2d20.na4u.ru/www/cache/com_content/*");
echo "категория $cat → тег $alias (id $tag), кэш сброшен" . PHP_EOL;
