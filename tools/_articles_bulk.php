<?php
/**
 * _articles_bulk.php — создать/обновить пачку материалов одним запуском.
 *
 * JSON на входе:
 *   {"catid": 51, "state": 1, "template": 511,
 *    "items": [{"title": "Нюка-Кола", "alias": "nuka-cola", "body": "<div …>"}]}
 *
 * Материал ищется по alias + catid (идемпотентно): есть — обновляется, нет — создаётся
 * вместе с asset-записью (nested set), как это делает _new_article.php.
 *
 * Запуск на сервере:
 *   php /tmp/_articles_bulk.php /tmp/drinks.json <site_root> [--dry]
 */

$file = $argv[1] ?? '';
$root = rtrim($argv[2] ?? '', '/');
$dry  = in_array('--dry', $argv, true);
if (!$file || !$root || !is_file($root . '/configuration.php')) {
    fwrite(STDERR, "usage: php _articles_bulk.php <json> <site_root> [--dry]\n");
    exit(1);
}
require $root . '/configuration.php';
$C = new JConfig();
$m = new mysqli($C->host, $C->user, $C->password, $C->db);
$m->set_charset('utf8mb4');
$p = $C->dbprefix;

$j       = json_decode(file_get_contents($file), true);
$catid   = (int) ($j['catid'] ?? 0);
$state   = (int) ($j['state'] ?? 1);
$tpl     = (int) ($j['template'] ?? 511);
$items   = $j['items'] ?? [];
if (!$catid || !$items) {
    fwrite(STDERR, "в JSON нет catid или items\n");
    exit(1);
}

// asset-родитель (com_content) и шаблон правил — берём один раз
$a = $m->query("SELECT id, rgt, level FROM {$p}assets WHERE name='com_content'")->fetch_row();
[$aid, $argt, $alevel] = [(int) $a[0], (int) $a[1], (int) $a[2]];
$rulesRow = $m->query("SELECT rules FROM {$p}assets WHERE name='com_content.article.{$tpl}'")->fetch_row();
$rules = $rulesRow ? $m->real_escape_string($rulesRow[0]) : '{}';

$created = $updated = 0;
$errors = [];

foreach ($items as $it) {
    $title = $m->real_escape_string($it['title']);
    $alias = $m->real_escape_string($it['alias']);
    $body  = $m->real_escape_string($it['body']);
    // attribs: по умолчанию прячем наш h2#own-title, чтобы не было двух заголовков
    // (RULES §19). Можно передать свой набор в item['attribs'].
    $attribs = $m->real_escape_string(json_encode(
        $it['attribs'] ?? ['show_own_title' => 1], JSON_UNESCAPED_UNICODE));
    if ($title === '' || $alias === '') {
        $errors[] = 'пропуск: пустой title/alias';
        continue;
    }

    $r = $m->query("SELECT id FROM {$p}content WHERE alias='{$alias}' AND catid={$catid} LIMIT 1");
    $id = ($r && $row = $r->fetch_row()) ? (int) $row[0] : 0;

    if ($id) {
        if ($dry) {
            echo "обновил бы id={$id} /{$alias}\n";
        } else {
            $m->query("UPDATE {$p}content SET title='{$title}', introtext='{$body}', `fulltext`='',
                       attribs='{$attribs}', state={$state}, modified=UTC_TIMESTAMP() WHERE id={$id}");
        }
        $updated++;
        continue;
    }

    if ($dry) {
        echo "создал бы /{$alias} — {$it['title']}\n";
        $created++;
        continue;
    }

    $sql = "INSERT INTO {$p}content
        (asset_id, title, alias, introtext, `fulltext`, state, catid, created, created_by,
         created_by_alias, modified, modified_by, checked_out, checked_out_time,
         publish_up, publish_down, images, urls, attribs, version, ordering,
         metakey, metadesc, access, hits, metadata, featured, language, note)
        SELECT 0, '{$title}', '{$alias}', '{$body}', '', {$state}, {$catid}, UTC_TIMESTAMP(), created_by,
         '', UTC_TIMESTAMP(), modified_by, NULL, NULL, UTC_TIMESTAMP(), NULL,
         '{}', '{}', '{$attribs}', 1,
         (SELECT IFNULL(MAX(c2.ordering), 0) + 1 FROM {$p}content c2 WHERE c2.catid = {$catid}),
         '', '', 1, 0, '', 0, '*', ''
        FROM {$p}content WHERE id={$tpl}";
    if (!$m->query($sql)) {
        $errors[] = "/{$alias}: " . $m->error;
        continue;
    }
    $id = $m->insert_id;

    $m->query("UPDATE {$p}assets SET lft = lft + 2 WHERE lft >= {$argt}");
    $m->query("UPDATE {$p}assets SET rgt = rgt + 2 WHERE rgt >= {$argt}");
    $m->query("INSERT INTO {$p}assets (parent_id, lft, rgt, level, name, title, rules)
               VALUES ({$aid}, {$argt}, " . ($argt + 1) . ", " . ($alevel + 1) . ",
                       'com_content.article.{$id}', '{$title}', '{$rules}')");
    $m->query("UPDATE {$p}content SET asset_id = " . $m->insert_id . " WHERE id={$id}");
    $created++;
}

echo "создано: {$created} | обновлено: {$updated} | ошибок: " . count($errors) . "\n";
foreach ($errors as $e) {
    fwrite(STDERR, "  " . $e . "\n");
}
if (!$dry) {
    shell_exec("find {$root}/cache -name '*.php' -delete 2>/dev/null");
    shell_exec("find {$root}/administrator/cache -name '*.php' -delete 2>/dev/null");
    echo "кэш сброшен\n";
}
