<?php
/**
 * menu_rebuild.php — пересобрать структуру меню прямым SQL (nested set + path).
 *
 * Нужно после ручной правки jos_menu.parent_id / alias: без пересборки lft/rgt
 * «поехали» и SEF-роутер Joomla отдаёт 404 на пункты меню.
 *
 * Запуск: php /tmp/menu_rebuild.php <site_root>
 *
 * Дерево обходится от корня (id=1) в порядке старого lft; проставляются
 * lft/rgt/level, затем path = path родителя + '/' + alias.
 * Родитель, которого нет в таблице, считается корнем.
 */
$root = rtrim($argv[1] ?? '', '/');
if (!$root || !is_file($root . '/configuration.php')) {
    fwrite(STDERR, "usage: php menu_rebuild.php <site_root>\n");
    exit(1);
}

$cfg = file_get_contents($root . '/configuration.php');
$get = function ($name) use ($cfg) {
    if (preg_match('/\$' . $name . "\s*=\s*'([^']*)'/", $cfg, $m)) return $m[1];
    if (preg_match('/\$' . $name . '\s*=\s*"([^"]*)"/', $cfg, $m)) return $m[1];
    return '';
};

$db = new mysqli($get('host'), $get('user'), $get('password'), $get('db'));
if ($db->connect_error) { fwrite(STDERR, 'БД: ' . $db->connect_error . "\n"); exit(1); }
$db->set_charset('utf8mb4');
$p = $get('dbprefix');

$res = $db->query("SELECT id, parent_id, alias, lft FROM {$p}menu ORDER BY lft, id");
$rows = [];
while ($r = $res->fetch_assoc()) { $rows[(int) $r['id']] = $r; }
if (!$rows) { fwrite(STDERR, "меню пустое\n"); exit(1); }

$children = [];
foreach ($rows as $id => $r) {
    if ($id === 1) { continue; }            // корень дерева, у него parent_id = 1
    $parent = (int) $r['parent_id'];
    if ($parent === $id || !isset($rows[$parent])) { $parent = 1; }
    $children[$parent][] = $id;
}
foreach ($children as &$ch) {
    usort($ch, function ($a, $b) use ($rows) {
        return ((int) $rows[$a]['lft'] <=> (int) $rows[$b]['lft']) ?: ($a <=> $b);
    });
}
unset($ch);

$updates = [];
$counter = 0;

$seen = [];
$assign = function ($id, $level, $parentPath) use (&$assign, &$updates, &$counter, $children, $rows, &$seen) {
    if (isset($seen[$id])) { return; }      // защита от петли в parent_id
    $seen[$id] = true;
    $path = $id === 1 ? '' : ($parentPath === '' ? $rows[$id]['alias'] : $parentPath . '/' . $rows[$id]['alias']);
    $lft = ++$counter;
    foreach ($children[$id] ?? [] as $childId) {
        $assign($childId, $level + 1, $path);
    }
    $rgt = ++$counter;
    $updates[$id] = [$lft, $rgt, $level, $path];
};

$assign(1, 0, '');

$stmt = $db->prepare("UPDATE {$p}menu SET lft = ?, rgt = ?, level = ?, path = ? WHERE id = ?");
$n = 0;
foreach ($updates as $id => $u) {
    [$lft, $rgt, $level, $path] = $u;
    $stmt->bind_param('iiisi', $lft, $rgt, $level, $path, $id);
    $stmt->execute();
    $n++;
}
echo "меню пересобрано, строк: $n\n";

foreach (glob($root . '/cache/*', GLOB_ONLYDIR) ?: [] as $d) {
    array_map('unlink', glob($d . '/*.{php,js,css,html}', GLOB_BRACE) ?: []);
}
echo "кэш сброшен\n";
