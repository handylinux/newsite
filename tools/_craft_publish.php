<?php
/**
 * _craft_publish.php — заливка раздела «Крафт»: категории, статьи, пункты меню.
 *
 *   php _craft_publish.php <site_root> <publish.json> [--apply]
 *
 * Данные готовит tools/build_kraft_publish.py (out/kraft/publish.json).
 * Идемпотентно: категория ищется по (alias, parent_id), статья — по (alias, catid),
 * пункт меню — по (menutype, alias). Повторный запуск обновляет, а не плодит.
 *
 * Структура:
 *   «Крафт» (корень, view=categories)
 *     └ 9 категорий с тегом витрины в пункте меню (pageclass_sfx = vitrina)
 *
 * После заливки обязательно прогнать menu_rebuild.php (nested set + path),
 * иначе SEF-адреса новых пунктов отдают 404.
 */
$root  = rtrim($argv[1] ?? '', '/');
$json  = $argv[2] ?? '';
$apply = in_array('--apply', $argv, true);
if (!$root || !$json || !is_file($root . '/configuration.php')) {
    fwrite(STDERR, "usage: php _craft_publish.php <site_root> <publish.json> [--apply]\n");
    exit(1);
}

require $root . '/configuration.php';
$C = new JConfig();
$m = new mysqli($C->host, $C->user, $C->password, $C->db);
if ($m->connect_error) { fwrite(STDERR, 'БД: ' . $m->connect_error . "\n"); exit(1); }
$m->set_charset('utf8mb4');
$p = $C->dbprefix;

$data = json_decode(file_get_contents($json), true);
if (!is_array($data)) { fwrite(STDERR, "плохой json\n"); exit(1); }

$e = function ($s) use ($m) { return $m->real_escape_string((string) $s); };
$extId = (int) ($m->query("SELECT extension_id FROM {$p}extensions
                           WHERE type='component' AND element='com_content'")->fetch_row()[0] ?? 0);
if (!$extId) { fwrite(STDERR, "нет com_content в extensions\n"); exit(1); }
$tplRow = $m->query("SELECT id FROM {$p}content WHERE state=1 ORDER BY id LIMIT 1")->fetch_row();
$tplArt = $tplRow ? (int) $tplRow[0] : 0;

/* ── 1. категории ─────────────────────────────────────────────────────── */
$catId = [];
function insertAsset(mysqli $m, string $p, string $name, string $title): int {
    $a = $m->query("SELECT id, rgt, level FROM {$p}assets WHERE name='com_content'")->fetch_row();
    [$aid, $argt, $alevel] = [(int) $a[0], (int) $a[1], (int) $a[2]];
    $m->query("UPDATE {$p}assets SET lft = lft + 2 WHERE lft >= $argt");
    $m->query("UPDATE {$p}assets SET rgt = rgt + 2 WHERE rgt >= $argt");
    $m->query("INSERT INTO {$p}assets (parent_id, lft, rgt, level, name, title, rules)
               VALUES ($aid, $argt, " . ($argt + 1) . ", " . ($alevel + 1) . ",
                       '$name', '$title', '{}')");
    return (int) $m->insert_id;
}

foreach ($data['categories'] as $cat) {
    $alias = $e($cat['alias']);
    $parentId = 1;
    if (!empty($cat['parent_alias']) && isset($catId[$cat['parent_alias']])) {
        $parentId = $catId[$cat['parent_alias']];
    }
    $title = $e($cat['title']);
    $r = $m->query("SELECT id FROM {$p}categories
                    WHERE alias='$alias' AND parent_id=$parentId AND extension='com_content' LIMIT 1");
    if ($r && $row = $r->fetch_row()) {
        $id = (int) $row[0];
        echo "  категория есть: {$cat['title']} (id=$id)\n";
        if ($apply) {
            $m->query("UPDATE {$p}categories SET title='$title', published=1 WHERE id=$id");
        }
    } elseif ($apply) {
        $pr = $m->query("SELECT rgt, level FROM {$p}categories WHERE id=$parentId")->fetch_row();
        if (!$pr) { fwrite(STDERR, "нет родителя $parentId\n"); exit(1); }
        [$rgt, $plevel] = [(int) $pr[0], (int) $pr[1]];
        $m->query("UPDATE {$p}categories SET rgt = rgt + 2 WHERE rgt >= $rgt");
        $m->query("UPDATE {$p}categories SET lft = lft + 2 WHERE lft > $rgt");
        $lft = $rgt;
        $m->query("INSERT INTO {$p}categories
            (asset_id, parent_id, lft, rgt, level, path, extension, title, alias, note, description,
             published, checked_out, checked_out_time, access, params, metadata, created_user_id,
             created_time, modified_user_id, modified_time, hits, language, version)
            VALUES (0, $parentId, $lft, " . ($lft + 1) . ", " . ($plevel + 1) . ", '$alias',
                    'com_content', '$title', '$alias', '', '', 1, NULL, NULL, 1,
                    '{\"category_layout\":\"\",\"image_alt\":\"\"}', '{\"author\":\"\",\"robots\":\"\"}',
                    0, UTC_TIMESTAMP(), 0, UTC_TIMESTAMP(), 0, '*', 1)");
        if ($m->error) { fwrite(STDERR, 'SQL: ' . $m->error . "\n"); exit(1); }
        $id = (int) $m->insert_id;
        $assetId = insertAsset($m, $p, 'com_content.category.' . $id, $title);
        $m->query("UPDATE {$p}categories SET asset_id = $assetId WHERE id=$id");
        echo "  категория создана: {$cat['title']} (id=$id)\n";
    } else {
        $id = -1;
        echo "  (dry) создать категорию {$cat['title']}\n";
    }
    $catId[$cat['alias']] = $id;
}

/* ── 2. статьи ────────────────────────────────────────────────────────── */
$nNew = $nUpd = 0;
foreach ($data['articles'] as $a) {
    $cid = $catId[$a['category']] ?? 0;
    if ($cid === 0) { continue; }
    $alias = $e($a['alias']);
    $title = $e($a['title']);
    $body  = $e($a['body']);
    $ord   = (int) $a['ordering'];
    $r = $m->query("SELECT id FROM {$p}content WHERE alias='$alias' AND catid=$cid LIMIT 1");
    $id = ($r && $row = $r->fetch_row()) ? (int) $row[0] : 0;
    if ($id) {
        $nUpd++;
        if ($apply) {
            $m->query("UPDATE {$p}content SET title='$title', introtext='$body', `fulltext`='',
                       state=1, ordering=$ord, modified=UTC_TIMESTAMP()
                       WHERE id=$id");
            if ($m->error) { fwrite(STDERR, "SQL $id: " . $m->error . "\n"); }
        }
        continue;
    }
    $nNew++;
    if (!$apply) { continue; }
    $sql = "INSERT INTO {$p}content
        (asset_id, title, alias, introtext, `fulltext`, state, catid, created, created_by,
         created_by_alias, modified, modified_by, checked_out, checked_out_time,
         publish_up, publish_down, images, urls, attribs, version, ordering,
         metakey, metadesc, access, hits, metadata, featured, language, note)
        SELECT 0, '$title', '$alias', '$body', '', 1, $cid, UTC_TIMESTAMP(), created_by,
         '', UTC_TIMESTAMP(), modified_by, NULL, NULL, UTC_TIMESTAMP(), NULL,
         '{}', '{}', '{}', 1, $ord, '', '', 1, 0, '', 0, '*', ''
        FROM {$p}content WHERE id=$tplArt";
    if (!$m->query($sql)) { fwrite(STDERR, "SQL: " . $m->error . "\n"); exit(1); }
    $id = (int) $m->insert_id;
    $assetId = insertAsset($m, $p, 'com_content.article.' . $id, $title);
    $m->query("UPDATE {$p}content SET asset_id = $assetId WHERE id=$id");
}
echo ($apply ? '' : '(dry) ') . "статьи: новых $nNew, обновлено $nUpd\n";

/* ── 3. пункты меню ───────────────────────────────────────────────────── */
$menuId = [];
foreach ($data['menu'] as $mi) {
    $alias = $e($mi['alias']);
    $title = $e($mi['title']);
    $cid = $catId[$mi['category']] ?? 0;
    if ($cid === 0) { continue; }
    $link = $mi['view'] === 'categories'
        ? "index.php?option=com_content&view=categories&id=$cid"
        : "index.php?option=com_content&view=category&layout=blog&id=$cid";
    $params = $e(json_encode($mi['params'], JSON_UNESCAPED_UNICODE));
    $parentId = 1;
    if (!empty($mi['parent_alias']) && isset($menuId[$mi['parent_alias']])) {
        $parentId = $menuId[$mi['parent_alias']];
    }
    $mtype = $e($mi['menutype'] ?? 'mainmenu');
    $r = $m->query("SELECT id FROM {$p}menu WHERE menutype='$mtype' AND alias='$alias' LIMIT 1");
    if ($r && $row = $r->fetch_row()) {
        $id = (int) $row[0];
        echo "  пункт меню есть: {$mi['title']} (id=$id, $mtype)\n";
        if ($apply) {
            $m->query("UPDATE {$p}menu SET title='$title', link='$link', params='$params',
                       published=1, component_id=$extId WHERE id=$id");
        }
    } elseif ($apply) {
        $m->query("INSERT INTO {$p}menu
            (menutype, title, alias, note, path, link, type, published, parent_id, level,
             component_id, checked_out, checked_out_time, browserNav, access, img,
             template_style_id, params, lft, rgt, home, language, client_id,
             publish_up, publish_down)
            VALUES ('$mtype', '$title', '$alias', '', '$alias', '$link', 'component', 1,
                    $parentId, 1, $extId, NULL, NULL, 0, 1, '',
                    0, '$params', 0, 0, 0, '*', 0, UTC_TIMESTAMP(), NULL)");
        if ($m->error) { fwrite(STDERR, 'SQL: ' . $m->error . "\n"); exit(1); }
        $id = (int) $m->insert_id;
        echo "  пункт меню создан: {$mi['title']} (id=$id, $mtype)\n";
    } else {
        $id = -1;
        echo "  (dry) создать пункт меню {$mi['title']}\n";
    }
    $menuId[$mi['alias']] = $id;
}

if ($apply) {
    foreach (glob($root . '/cache/*', GLOB_ONLYDIR) ?: [] as $d) {
        array_map('unlink', glob($d . '/*.{php,js,css,html}', GLOB_BRACE) ?: []);
    }
    echo "кэш сброшен\n";
    echo "Дальше: php tools/menu_rebuild.php $root\n";
}
