<?php
/**
 * remove_broken_images.php — убрать из текстов статей <img>, которые ссылаются на
 * несуществующие файлы. Нужно для «брони»: генератор вставлял /images/armor/<алиас>.png,
 * а картинок нет ни на новом, ни на старом сайте — страница показывала битую иконку.
 *
 * Запуск: php /tmp/remove_broken_images.php <site_root> [--dry]
 */
$root = rtrim($argv[1] ?? '', '/');
$dry = in_array('--dry', $argv, true);
$cfg = file_get_contents($root . '/configuration.php');
$g = function ($n) use ($cfg) { return preg_match('/\$' . $n . "\s*=\s*'([^']*)'/", $cfg, $m) ? $m[1] : ''; };
$db = new mysqli($g('host'), $g('user'), $g('password'), $g('db'));
$db->set_charset('utf8mb4');
$p = $g('dbprefix');

$res = $db->query("SELECT id, alias, introtext FROM {$p}content WHERE state = 1 AND introtext LIKE '%<img%'");
$stmt = $db->prepare("UPDATE {$p}content SET introtext = ? WHERE id = ?");
$nArt = 0; $nImg = 0; $list = [];
while ($row = $res->fetch_assoc()) {
    $removed = 0;
    $new = preg_replace_callback('#<img\b[^>]*>#i', function ($m) use ($root, &$removed) {
        if (!preg_match('#src="((?:/)?images/[^"]+)"#i', $m[0], $s)) { return $m[0]; }
        $rel = '/' . ltrim($s[1], '/');
        if (is_file($root . $rel)) { return $m[0]; }
        $removed++;                                     // файла нет — выкидываем тег
        return '';
    }, $row['introtext'], -1, $cnt);
    if (!$removed) { continue; }
    $nArt++; $nImg += $removed; $list[] = $row['alias'] . ' (' . $removed . ')';
    if ($dry) { continue; }
    $stmt->bind_param('si', $new, $row['id']);
    $stmt->execute();
}
echo ($dry ? '(dry) ' : '') . "статей: $nArt | удалено битых <img>: $nImg\n";
echo '   ' . implode(', ', array_slice($list, 0, 15)) . "\n";
if (!$dry && $nArt) {
    foreach (glob($root . '/cache/*', GLOB_ONLYDIR) ?: [] as $d) { array_map('unlink', glob($d . '/*.{php,js,css,html}', GLOB_BRACE) ?: []); }
    echo "кэш сброшен\n";
}
