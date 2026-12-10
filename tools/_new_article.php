<?php
// _new_article.php <json> [site_root]
// Создать/обновить материал com_content по alias. JSON: {title, alias, catid, body, template}
// Asset Joomla (com_content.article.<id>) создаётся корректно (nested set), кэш чистится.
chdir($argv[2] ?? '/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$C = new JConfig();
$m = new mysqli($C->host, $C->user, $C->password, $C->db);
$m->set_charset('utf8mb4');
$p = $C->dbprefix;
$j = json_decode(file_get_contents($argv[1]), true);
foreach (['title', 'alias', 'catid', 'body'] as $k) {
    if (!isset($j[$k])) { fwrite(STDERR, "нет поля $k\n"); exit(1); }
}
$title = $m->real_escape_string($j['title']);
$alias = $m->real_escape_string($j['alias']);
$body  = $m->real_escape_string($j['body']);
$catid = (int)$j['catid'];
$tpl   = (int)($j['template'] ?? 511);

$r = $m->query("SELECT id FROM {$p}content WHERE alias='$alias' AND catid=$catid LIMIT 1");
$id = ($r && $row = $r->fetch_row()) ? (int)$row[0] : 0;

if ($id) {
    $m->query("UPDATE {$p}content SET title='$title', introtext='$body', `fulltext`='',
               state=1, modified=UTC_TIMESTAMP(), publish_up=IFNULL(publish_up,UTC_TIMESTAMP()) WHERE id=$id");
    echo "обновлено: id=$id\n";
} else {
    $sql = "INSERT INTO {$p}content
        (asset_id, title, alias, introtext, `fulltext`, state, catid, created, created_by,
         created_by_alias, modified, modified_by, checked_out, checked_out_time,
         publish_up, publish_down, images, urls, attribs, version, ordering,
         metakey, metadesc, access, hits, metadata, featured, language, note)
        SELECT 0, '$title', '$alias', '$body', '', 1, $catid, UTC_TIMESTAMP(), created_by,
         '', UTC_TIMESTAMP(), modified_by, NULL, NULL, UTC_TIMESTAMP(), NULL,
         '{}', '{}', '{}', 1,
         (SELECT IFNULL(MAX(c2.ordering), 0) + 1 FROM {$p}content c2 WHERE c2.catid = $catid),
         '', '', 1, 0, '', 0, '*', ''
        FROM {$p}content WHERE id=$tpl";
    if (!$m->query($sql)) { fwrite(STDERR, "SQL: " . $m->error . "\n"); exit(1); }
    $id = $m->insert_id;

    // asset: вкладываем в com_content, сдвигая nested set
    $a = $m->query("SELECT id, rgt, level FROM {$p}assets WHERE name='com_content'")->fetch_row();
    [$aid, $argt, $alevel] = [(int)$a[0], (int)$a[1], (int)$a[2]];
    $rules = $m->query("SELECT rules FROM {$p}assets WHERE name='com_content.article.{$tpl}'");
    $rules = ($rr = $rules->fetch_row()) ? $m->real_escape_string($rr[0]) : '{}';
    $m->query("UPDATE {$p}assets SET lft = lft + 2 WHERE lft >= $argt");
    $m->query("UPDATE {$p}assets SET rgt = rgt + 2 WHERE rgt >= $argt");
    $m->query("INSERT INTO {$p}assets (parent_id, lft, rgt, level, name, title, rules)
               VALUES ($aid, $argt, ".($argt + 1).", ".($alevel + 1).",
                       'com_content.article.$id', '$title', '$rules')");
    $m->query("UPDATE {$p}content SET asset_id = " . $m->insert_id . " WHERE id=$id");
    echo "создано: id=$id\n";
}

$root = trim(shell_exec('pwd'));
shell_exec("find $root/cache -name '*.php' -delete 2>/dev/null");
echo "кэш сброшен\n";
