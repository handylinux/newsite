<?php
/**
 * menu_params.php — слить ключи в params пункта меню (блоговые настройки, класс страницы).
 *
 * Запуск на сервере:
 *   php /tmp/menu_params.php <menu_id> '<json-патч>' <site_root> [--dry]
 * Пример:
 *   php /tmp/menu_params.php 124 '{"pageclass_sfx":"vitrina folder-food","num_intro_articles":24,"num_columns":3}' \
 *       /home/c54016/fallout2d20.na4u.ru/www
 *
 * Ключи с «@» — не params, а колонки меню: @parent_id, @alias, @published, @access.
 * После их смены path пересобирается из path родителя и алиаса
 * (Joomla хранит path строкой; без пересборки SEF-ссылка не меняется).
 *
 * Берёт configuration.php из <site_root>, правит ТОЛЬКО jos_menu.params нужной записи,
 * остальные ключи сохраняются. Бэкап: /tmp/menu-params-<id>-<ts>.json
 */
error_reporting(E_ALL);

$id    = (int) ($argv[1] ?? 0);
$patch = json_decode($argv[2] ?? '{}', true);
$root  = rtrim($argv[3] ?? '', '/');
$dry   = in_array('--dry', $argv, true);

if (!$id || !is_array($patch) || !$root) {
    fwrite(STDERR, "usage: php menu_params.php <menu_id> '<json>' <site_root> [--dry]\n");
    exit(1);
}

$cfgFile = $root . '/configuration.php';
if (!is_file($cfgFile)) { fwrite(STDERR, "нет $cfgFile\n"); exit(1); }
$cfg = file_get_contents($cfgFile);
$get = function ($name) use ($cfg) {
    if (preg_match('/\$' . $name . "\s*=\s*'([^']*)'/", $cfg, $m)) return $m[1];
    if (preg_match('/\$' . $name . '\s*=\s*"([^"]*)"/', $cfg, $m)) return $m[1];
    return '';
};

$db = @new mysqli($get('host'), $get('user'), $get('password'), $get('db'), (int) ($get('dbprefix') ? 0 : 0));
if ($db->connect_error) { fwrite(STDERR, 'БД: ' . $db->connect_error . "\n"); exit(1); }
$db->set_charset('utf8mb4');

$prefix = $get('dbprefix');
$res = $db->query("SELECT id, title, params FROM {$prefix}menu WHERE id = $id");
$row = $res ? $res->fetch_assoc() : null;
if (!$row) { fwrite(STDERR, "пункт меню $id не найден\n"); exit(1); }

$params = json_decode($row['params'] ?: '{}', true) ?: [];
$before = $params;
$cols = [];
foreach ($patch as $k => $v) {
    if (str_starts_with($k, '@')) { $cols[substr($k, 1)] = $v; }
    else { $params[$k] = $v; }
}

file_put_contents('/tmp/menu-params-' . $id . '-' . date('Ymd-His') . '.json',
    json_encode(['id' => $id, 'title' => $row['title'], 'before' => $before], JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT));

$json = json_encode($params, JSON_UNESCAPED_UNICODE);
echo "пункт {$id} «{$row['title']}»\n";
foreach ($patch as $k => $v) {
    $old = str_starts_with($k, '@') ? null : ($before[$k] ?? null);
    if (str_starts_with($k, '@')) {
        $c = substr($k, 1);
        $r2 = $db->query("SELECT `$c` AS v FROM {$prefix}menu WHERE id = $id");
        $old = $r2 ? ($r2->fetch_assoc()['v'] ?? null) : null;
    }
    echo sprintf("  %-22s %s → %s\n", $k, json_encode($old, JSON_UNESCAPED_UNICODE), json_encode($v, JSON_UNESCAPED_UNICODE));
}

if ($dry) { echo "(dry) не записано\n"; exit(0); }

$db->query("UPDATE {$prefix}menu SET params = '" . $db->real_escape_string($json) . "' WHERE id = $id");

if ($cols) {
    $sets = [];
    foreach ($cols as $c => $v) {
        if (!in_array($c, ['parent_id', 'alias', 'published', 'access', 'menutype', 'title'], true)) {
            fwrite(STDERR, "колонка @$c не разрешена\n"); exit(1);
        }
        $sets[] = "`$c` = " . (is_int($v) ? (int) $v : "'" . $db->real_escape_string((string) $v) . "'");
    }
    $db->query("UPDATE {$prefix}menu SET " . implode(', ', $sets) . " WHERE id = $id");
    // path = path родителя + '/' + alias
    $r3 = $db->query("SELECT m.alias, m.parent_id, p.path AS ppath FROM {$prefix}menu m "
        . "LEFT JOIN {$prefix}menu p ON p.id = m.parent_id WHERE m.id = $id");
    $m3 = $r3->fetch_assoc();
    $path = $m3['ppath'] ? $m3['ppath'] . '/' . $m3['alias'] : $m3['alias'];
    $db->query("UPDATE {$prefix}menu SET path = '" . $db->real_escape_string($path) . "' WHERE id = $id");
    echo "path = $path\n";
}
echo "обновлено\n";

// чистим кэш Joomla
foreach (glob($root . '/cache/*', GLOB_ONLYDIR | GLOB_NOSORT) ?: [] as $d) {
    if (basename($d) === 'index.html') continue;
    array_map('unlink', glob($d . '/*.{php,js,css,html}', GLOB_BRACE) ?: []);
}
echo "кэш сброшен\n";
