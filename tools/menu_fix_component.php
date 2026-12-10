<?php
/**
 * menu_fix_component.php — проставить jos_menu.component_id для пунктов com_content.
 *
 * Зачем: SiteMenu в Joomla 5 джойнит #__extensions по component_id и строит route
 * (и SEF-разбор) только для пунктов с известным компонентом. Пункт с component_id=0
 * есть в меню и работает по &Itemid=, но его «человеческий» URL отдаёт 404.
 *
 * Запуск: php /tmp/menu_fix_component.php <site_root> [--dry]
 */
$root = rtrim($argv[1] ?? '', '/');
$dry  = in_array('--dry', $argv, true);
if (!$root || !is_file($root . '/configuration.php')) { fwrite(STDERR, "usage: php menu_fix_component.php <site_root> [--dry]\n"); exit(1); }

$cfg = file_get_contents($root . '/configuration.php');
$g = function ($n) use ($cfg) { return preg_match('/\$' . $n . "\s*=\s*'([^']*)'/", $cfg, $m) ? $m[1] : ''; };
$db = new mysqli($g('host'), $g('user'), $g('password'), $g('db'));
if ($db->connect_error) { fwrite(STDERR, 'БД: ' . $db->connect_error . "\n"); exit(1); }
$db->set_charset('utf8mb4');
$p = $g('dbprefix');

$ext = $db->query("SELECT extension_id FROM {$p}extensions WHERE type='component' AND element='com_content' LIMIT 1")->fetch_row()[0] ?? 0;
if (!$ext) { fwrite(STDERR, "com_content не найден в extensions\n"); exit(1); }

$res = $db->query("SELECT id, title, path, component_id, link FROM {$p}menu
                   WHERE link LIKE 'index.php?option=com_content%' AND component_id <> $ext
                   ORDER BY lft");
$n = 0;
while ($r = $res->fetch_assoc()) {
    echo "  {$r['id']} «{$r['title']}» {$r['path']}: component_id {$r['component_id']} → $ext\n";
    if (!$dry) { $db->query("UPDATE {$p}menu SET component_id = $ext WHERE id = " . (int) $r['id']); }
    $n++;
}
echo ($dry ? '(dry) ' : '') . "пунктов с пустым компонентом: $n\n";

if (!$dry) {
    foreach (glob($root . '/cache/*', GLOB_ONLYDIR) ?: [] as $d) {
        array_map('unlink', glob($d . '/*.{php,js,css,html}', GLOB_BRACE) ?: []);
    }
    echo "кэш сброшен\n";
}
