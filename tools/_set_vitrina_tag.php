<?php
/**
 * _set_vitrina_tag.php [site_root] [--dry]
 * 1) заводит служебные теги vitrina-2 / vitrina-3 / vitrina-4 (идемпотентно);
 * 2) ставит категории 51 «Препараты» тег vitrina-4 и снимает старый vitrina;
 * 3) убирает из публикации тестовые пункты меню (menutype=test) — они
 *    перехватывали SEF-адреса статей категории 51 (/vitrina-4/addictol);
 * 4) чистит кэш.
 * Правило: вид витрины задаётся ТОЛЬКО тегом категории. Пункт меню и мета-ключи
 * — вспомогательные, для тестов.
 */
$root = rtrim($argv[1] ?? '/home/c54016/fallout2d20.na4u.ru/www', '/');
$dry  = in_array('--dry', $argv, true);
chdir($root);
require 'configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
if ($m->connect_error) { fwrite(STDERR, 'БД: ' . $m->connect_error . "\n"); exit(1); }
$m->set_charset('utf8mb4');
$p = $c->dbprefix;
$die = static function (string $msg) { fwrite(STDERR, $msg . "\n"); exit(1); };

// ── 1. теги ────────────────────────────────────────────────────────────────
$need = ['vitrina-2', 'vitrina-3', 'vitrina-4'];
$tagId = [];
foreach ($need as $alias) {
    $a = $m->real_escape_string($alias);
    $r = $m->query("SELECT id FROM {$p}tags WHERE alias='$a' LIMIT 1");
    if ($r && $r->num_rows) { $tagId[$alias] = (int) $r->fetch_row()[0]; echo "тег $alias уже есть: id {$tagId[$alias]}\n"; continue; }
    if ($dry) { echo "(dry) создать тег $alias\n"; continue; }

    $rootRow = $m->query("SELECT id, rgt FROM {$p}tags WHERE parent_id=0 ORDER BY lft LIMIT 1")->fetch_assoc()
        ?: $die('нет ROOT-тега');
    $rid = (int) $rootRow['id'];
    $rgt = (int) $rootRow['rgt'];
    $m->begin_transaction();
    $m->query("UPDATE {$p}tags SET rgt = rgt + 2 WHERE rgt >= $rgt");
    $m->query("UPDATE {$p}tags SET lft = lft + 2 WHERE lft >= $rgt AND id <> $rid");
    $m->query("INSERT INTO {$p}tags
        (parent_id, lft, rgt, level, path, title, alias, note, description, published, checked_out,
         checked_out_time, access, params, metadesc, metakey, metadata, created_user_id, created_time,
         created_by_alias, modified_user_id, modified_time, images, urls, hits, language, version,
         publish_up, publish_down)
        VALUES (1, $rgt, " . ($rgt + 1) . ", 1, '$a', '$a', '$a',
                'служебный маркер витрины: число столбцов', '', 1, NULL, NULL, 1, '{}', '', '', '{}',
                0, UTC_TIMESTAMP(), '', 0, UTC_TIMESTAMP(), '{}', '{}', 0, '*', 1, NULL, NULL)");
    $m->commit();
    $tagId[$alias] = (int) $m->insert_id;
    echo "тег $alias создан: id {$tagId[$alias]}\n";
}

// ── 2. тег категории 51 ────────────────────────────────────────────────────
$catId = 51;
$keep = $tagId['vitrina-4'] ?? 0;
if ($keep && !$dry) {
    $m->query("DELETE FROM {$p}contentitem_tag_map WHERE type_alias='com_content.category'
               AND content_item_id=$catId AND tag_id<>$keep");
    $exists = $m->query("SELECT 1 FROM {$p}contentitem_tag_map WHERE type_alias='com_content.category'
                         AND content_item_id=$catId AND tag_id=$keep")->num_rows;
    if (!$exists) {
        $m->query("INSERT INTO {$p}contentitem_tag_map (type_alias, core_content_id, content_item_id, tag_id, tag_date, type_id)
                   VALUES ('com_content.category', 0, $catId, $keep, UTC_TIMESTAMP(), 0)");
    }
    echo "категория $catId → тег vitrina-4 (id $keep)\n";
} elseif ($dry) {
    echo "(dry) категория $catId → vitrina-4\n";
}

// ── 3. тестовые пункты меню — из публикации ────────────────────────────────
if (!$dry) {
    $m->query("UPDATE {$p}menu SET published = -2 WHERE menutype='test' AND published = 1");
    echo "тестовые пункты сняты с публикации: {$m->affected_rows}\n";
}

// ── 4. кэш ─────────────────────────────────────────────────────────────────
if (!$dry) {
    foreach (glob($root . '/cache/*', GLOB_ONLYDIR) ?: [] as $d) {
        array_map('unlink', glob($d . '/*') ?: []);
    }
    echo "кэш очищен\n";
}
