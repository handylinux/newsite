<?php
/**
 * menu_add.php — добавить пункт меню прямым SQL (lft/rgt пересчитываются).
 *
 * Запуск:
 *   php /tmp/menu_add.php '<json>' <site_root> [--dry]
 * где json:
 *   {"menutype":"mainmenu","title":"DLC и сценарии","alias":"dlc","parent_id":1,
 *    "link":"index.php?option=com_content&view=categories&id=15",
 *    "params":{"pageclass_sfx":"vitrina","num_intro_articles":"24"}}
 *
 * Новый пункт вставляется последним ребёнком parent_id: lft = родительский rgt,
 * все узлы правее сдвигаются на 2. После вставки проставляется path и кэш чистится.
 */
$arg  = json_decode($argv[1] ?? '{}', true);
$root = rtrim($argv[2] ?? '', '/');
$dry  = in_array('--dry', $argv, true);
if (!$arg || !$root) { fwrite(STDERR, "usage: php menu_add.php '<json>' <site_root> [--dry]\n"); exit(1); }

$cfg = file_get_contents($root . '/configuration.php');
$g = function ($n) use ($cfg) { return preg_match('/\$' . $n . "\s*=\s*'([^']*)'/", $cfg, $m) ? $m[1] : ''; };
$db = new mysqli($g('host'), $g('user'), $g('password'), $g('db'));
if ($db->connect_error) { fwrite(STDERR, 'БД: ' . $db->connect_error . "\n"); exit(1); }
$db->set_charset('utf8mb4');
$p = $g('dbprefix');

$menutype = $arg['menutype'] ?? 'mainmenu';
$title    = $arg['title'] ?? 'Новый пункт';
$alias    = $arg['alias'] ?? preg_replace('/[^a-z0-9\-]+/', '-', strtolower($title));
$parent   = (int) ($arg['parent_id'] ?? 1);
$link     = $arg['link'] ?? 'index.php?option=com_content&view=featured';
$params   = json_encode($arg['params'] ?? [], JSON_UNESCAPED_UNICODE);
$component = 0;
if (preg_match('/option=([a-z0-9_]+)/', $link, $m)) {
    $el = $db->real_escape_string($m[1]);
    $r = $db->query("SELECT extension_id FROM {$p}extensions WHERE type='component' AND element='$el' LIMIT 1");
    $component = (int) ($r->fetch_row()[0] ?? 0);
}

$pr = $db->query("SELECT rgt, level FROM {$p}menu WHERE id = $parent")->fetch_assoc();
if (!$pr) { fwrite(STDERR, "родитель $parent не найден\n"); exit(1); }
$lft = (int) $pr['rgt'];
$level = (int) $pr['level'] + 1;

$exists = $db->query("SELECT id FROM {$p}menu WHERE menutype='$menutype' AND alias='" . $db->real_escape_string($alias) . "' AND parent_id=$parent")->fetch_row();
if ($exists) { echo "пункт уже есть: id {$exists[0]}\n"; exit(0); }

echo "добавляю: $title ($menutype, parent $parent, lft $lft, уровень $level, компонент $component)\n";
if ($dry) { echo "(dry)\n"; exit(0); }

$db->begin_transaction();
try {
    $db->query("UPDATE {$p}menu SET rgt = rgt + 2 WHERE rgt >= $lft");
    $db->query("UPDATE {$p}menu SET lft = lft + 2 WHERE lft >= $lft");
    $db->query("UPDATE {$p}menu SET rgt = rgt + 2 WHERE id = $parent");
    $t = $db->real_escape_string($title);
    $l = $db->real_escape_string($link);
    $pa = $db->real_escape_string($params);
    $db->query("INSERT INTO {$p}menu
        (menutype, title, alias, note, path, link, type, published, parent_id, level, component_id,
         browserNav, access, img, template_style_id, params, lft, rgt, home, language, client_id, publish_up, publish_down)
        VALUES ('$menutype', '$t', '" . $db->real_escape_string($alias) . "', '', '', '$l', 'component', 1, $parent, $level, $component,
         0, 1, '', 0, '$pa', $lft, " . ($lft + 1) . ", 0, '*', 0, NULL, NULL)");
    $id = $db->insert_id;

    // path = path родителя + '/' + alias
    $pp = $db->query("SELECT path FROM {$p}menu WHERE id = $parent")->fetch_row()[0] ?? '';
    $path = $pp ? $pp . '/' . $alias : $alias;
    $db->query("UPDATE {$p}menu SET path = '" . $db->real_escape_string($path) . "' WHERE id = $id");
    $db->commit();
    echo "id $id, path $path\n";
} catch (Throwable $e) {
    $db->rollback();
    fwrite(STDERR, 'ошибка: ' . $e->getMessage() . "\n");
    exit(1);
}

foreach (glob($root . '/cache/*', GLOB_ONLYDIR) ?: [] as $d) {
    array_map('unlink', glob($d . '/*.{php,js,css,html}', GLOB_BRACE) ?: []);
}
echo "кэш сброшен\n";
