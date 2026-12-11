<?php
/**
 * _create_fields.php — создать/обновить кастомные поля (com_fields) по JSON.
 *
 *   php /tmp/_create_fields.php /tmp/fields.json <site_root> [--dry]
 *
 * JSON:
 *   {
 *     "fields": [
 *       {"name":"f2_weight","title":"Вес","type":"number","categories":[50,51],
 *        "params":{},"fieldparams":{}},
 *       {"name":"f2_duration","title":"Длительность","type":"list","categories":[50,51],
 *        "fieldparams":{"options":[{"name":"мгновенно","value":"мгновенно"}, ...]}}
 *     ],
 *     "values": { "f2_weight": { "564": "0,1", "565": "0,5" } }
 *   }
 *
 * Идемпотентно: поле ищется по `name` + context. Есть — обновляются title/type/
 * params и привязка к категориям, нет — создаётся вместе с asset-записью
 * (com_fields.field.<id>), как это делает админка Joomla.
 * Значения пишутся в #__fields_values (item_id = id материала).
 */

$file = $argv[1] ?? '';
$root = rtrim($argv[2] ?? '', '/');
$dry  = in_array('--dry', $argv, true);
if (!$file || !is_file($file) || !$root || !is_file($root . '/configuration.php')) {
    fwrite(STDERR, "usage: php _create_fields.php <json> <site_root> [--dry]\n");
    exit(1);
}
require $root . '/configuration.php';
$C = new JConfig();
$m = new mysqli($C->host, $C->user, $C->password, $C->db);
if ($m->connect_error) {
    fwrite(STDERR, 'БД: ' . $m->connect_error . "\n");
    exit(1);
}
$m->set_charset('utf8mb4');
$p = $C->dbprefix;

$j         = json_decode(file_get_contents($file), true);
$fields    = $j['fields'] ?? [];
$values    = $j['values'] ?? [];
$context   = $j['context'] ?? 'com_content.article';
if (!$fields && !$values) {
    fwrite(STDERR, "в JSON нет ни fields, ни values\n");
    exit(1);
}

// Автор полей — первый суперпользователь.
$row = $m->query("SELECT user_id FROM {$p}user_usergroup_map WHERE group_id = 8 ORDER BY user_id LIMIT 1")->fetch_row();
$uid = $row ? (int) $row[0] : 0;

// Родительский asset com_fields (под ним живут все поля).
$pa = $m->query("SELECT id, rgt, level FROM {$p}assets WHERE name = 'com_fields' LIMIT 1")->fetch_row();
if (!$pa) {
    fwrite(STDERR, "нет asset-записи com_fields — сначала сохраните любое поле в админке\n");
    exit(1);
}
[$parentAsset, $parentRgt, $parentLevel] = [(int) $pa[0], (int) $pa[1], (int) $pa[2]];
$rulesRow = $m->query("SELECT rules FROM {$p}assets WHERE id = {$parentAsset}")->fetch_row();
$assetRules = $m->real_escape_string($rulesRow ? (string) $rulesRow[0] : '{}');

$made = $upd = 0;
foreach ($fields as $f) {
    $name  = preg_replace('/[^a-z0-9_]/', '', strtolower($f['name'] ?? ''));
    $title = $m->real_escape_string($f['title'] ?? $name);
    $type  = $m->real_escape_string($f['type'] ?? 'text');
    if ($name === '') {
        continue;
    }
    $params      = $m->real_escape_string(json_encode($f['params'] ?? new stdClass(), JSON_UNESCAPED_UNICODE));
    $fieldparams = $m->real_escape_string(json_encode($f['fieldparams'] ?? new stdClass(), JSON_UNESCAPED_UNICODE));
    $label       = $m->real_escape_string($f['label'] ?? $title);
    $desc        = $m->real_escape_string($f['description'] ?? '');

    $r  = $m->query("SELECT id FROM {$p}fields WHERE name = '{$name}' AND context = '{$context}' LIMIT 1");
    $id = ($r && $row2 = $r->fetch_row()) ? (int) $row2[0] : 0;

    if ($id) {
        if (!$dry) {
            $m->query("UPDATE {$p}fields SET title = '{$title}', label = '{$label}', type = '{$type}',
                       params = '{$params}', fieldparams = '{$fieldparams}', description = '{$desc}',
                       modified_time = UTC_TIMESTAMP(), modified_by = {$uid}
                       WHERE id = {$id}");
        }
        $upd++;
    } else {
        if ($dry) {
            echo "создал бы поле {$name} ({$type}) — {$title}\n";
            $made++;
            continue;
        }
        $ord = $m->query("SELECT IFNULL(MAX(ordering), 0) + 1 FROM {$p}fields WHERE context = '{$context}'")->fetch_row()[0];
        $ok = $m->query("INSERT INTO {$p}fields
            (asset_id, context, group_id, title, name, label, type, note, description, state,
             required, only_use_in_subform, ordering, params, fieldparams, language,
             created_time, created_user_id, modified_time, modified_by, access)
            VALUES (0, '{$context}', 0, '{$title}', '{$name}', '{$label}', '{$type}', '', '{$desc}', 1,
                    0, 0, {$ord}, '{$params}', '{$fieldparams}', '*',
                    UTC_TIMESTAMP(), {$uid}, UTC_TIMESTAMP(), {$uid}, 1)");
        if (!$ok) {
            fwrite(STDERR, "  {$name}: " . $m->error . "\n");
            continue;
        }
        $id = $m->insert_id;

        // asset для поля: последний ребёнок com_fields
        $m->query("UPDATE {$p}assets SET rgt = rgt + 2 WHERE rgt >= {$parentRgt}");
        $m->query("UPDATE {$p}assets SET lft = lft + 2 WHERE lft >= {$parentRgt}");
        $m->query("INSERT INTO {$p}assets (parent_id, lft, rgt, level, name, title, rules)
                   VALUES ({$parentAsset}, {$parentRgt}, " . ($parentRgt + 1) . ", " . ($parentLevel + 1) . ",
                           'com_fields.field.{$id}', '{$title}', '{$assetRules}')");
        $m->query("UPDATE {$p}fields SET asset_id = " . $m->insert_id . " WHERE id = {$id}");
        echo "поле создано: {$name} (id={$id})\n";
        $made++;
    }

    // привязка к категориям
    foreach ((array) ($f['categories'] ?? []) as $catid) {
        $catid = (int) $catid;
        if (!$catid || $dry) {
            continue;
        }
        $m->query("INSERT IGNORE INTO {$p}fields_categories (field_id, category_id) VALUES ({$id}, {$catid})");
    }
}

// --- значения -------------------------------------------------------------
$vset = 0;
foreach ($values as $name => $map) {
    $r  = $m->query("SELECT id FROM {$p}fields WHERE name = '" . $m->real_escape_string($name) . "' AND context = '{$context}' LIMIT 1");
    $fid = ($r && $row3 = $r->fetch_row()) ? (int) $row3[0] : 0;
    if (!$fid) {
        fwrite(STDERR, "  нет поля {$name} — значения пропущены\n");
        continue;
    }
    foreach ($map as $itemId => $value) {
        $itemId = (string) (int) $itemId;
        $val    = $m->real_escape_string((string) $value);
        if ($dry || $itemId === '0') {
            $vset++;
            continue;
        }
        $m->query("DELETE FROM {$p}fields_values WHERE field_id = {$fid} AND item_id = '{$itemId}'");
        if ($val !== '') {
            $m->query("INSERT INTO {$p}fields_values (field_id, item_id, value) VALUES ({$fid}, '{$itemId}', '{$val}')");
        }
        $vset++;
    }
}

echo ($dry ? '[dry] ' : '') . "полей создано: {$made} | обновлено: {$upd} | значений записано: {$vset}\n";
if (!$dry) {
    shell_exec("find {$root}/cache -name '*.php' -delete 2>/dev/null");
    shell_exec("find {$root}/administrator/cache -name '*.php' -delete 2>/dev/null");
    echo "кэш сброшен\n";
}
