<?php
/**
 * fix_missing_perk_images.php — у 86 перков в тексте лежит <img> на файл, которого нет
 * ни на новом, ни на старом сайте (проверено: в images/perks/images обоих сайтов 123 файла,
 * имена не совпадают). Сейчас такие картинки спасает onerror → default.png, но браузер
 * всё равно делает 87 лишних 404-запросов на каждую загрузку /perki.
 * Заменяем битые src на default.png — вид тот же, 404-х нет.
 *
 * Запуск: php /tmp/fix_missing_perk_images.php <site_root> [--dry]
 */
$root = rtrim($argv[1] ?? '', '/');
$dry = in_array('--dry', $argv, true);
$cfg = file_get_contents($root . '/configuration.php');
$g = function ($n) use ($cfg) { return preg_match('/\$' . $n . "\s*=\s*'([^']*)'/", $cfg, $m) ? $m[1] : ''; };
$db = new mysqli($g('host'), $g('user'), $g('password'), $g('db'));
$db->set_charset('utf8mb4');
$p = $g('dbprefix');

$res = $db->query("SELECT id, alias, introtext FROM {$p}content WHERE introtext LIKE '%images/perks/images/%'");
$stmt = $db->prepare("UPDATE {$p}content SET introtext = ? WHERE id = ?");
$nArt = 0; $nImg = 0;
while ($row = $res->fetch_assoc()) {
    $new = preg_replace_callback('#(src=")(/?)images/perks/images/([^"/]+)"#i',
        function ($m) use ($root) {
            $rel = 'images/perks/images/' . $m[3];
            return is_file($root . '/' . $rel) ? $m[0] : $m[1] . '/images/perks/images/default.png"';
        }, $row['introtext'], -1, $cnt);
    if (!$cnt) { continue; }
    $nImg += $cnt; $nArt++;
    if ($dry) { echo "  (dry) {$row['alias']}: $cnt\n"; continue; }
    $stmt->bind_param('si', $new, $row['id']);
    $stmt->execute();
}
echo ($dry ? '(dry) ' : '') . "статей: $nArt | ссылок проверено: $nImg\n";
if (!$dry) {
    foreach (glob($root . '/cache/*', GLOB_ONLYDIR) ?: [] as $d) { array_map('unlink', glob($d . '/*.{php,js,css,html}', GLOB_BRACE) ?: []); }
    echo "кэш сброшен\n";
}
