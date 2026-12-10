<?php
/**
 * rewrite_hero_images.php — в статьях каталога заменить картинку шапки на превью.
 *
 * В разметке статей картинка стоит в <div class="hero-img"><img src="…"></div>,
 * и это исходный файл: PNG по 1.5 МБ, webp по 200 КБ. Превью 560 px уже сделаны
 * скриптом make_card_thumbs.php в images/hero/<алиас>.webp — подставляем его.
 * Исходник остаётся на диске (в БД просто перестаём на него ссылаться).
 *
 * Запуск: php /tmp/rewrite_hero_images.php <site_root> [--dry]
 */
$root = rtrim($argv[1] ?? '', '/');
$dry  = in_array('--dry', $argv, true);
if (!$root || !is_file($root . '/configuration.php')) { fwrite(STDERR, "usage: php rewrite_hero_images.php <site_root> [--dry]\n"); exit(1); }

$cfg = file_get_contents($root . '/configuration.php');
$g = function ($n) use ($cfg) { return preg_match('/\$' . $n . "\s*=\s*'([^']*)'/", $cfg, $m) ? $m[1] : ''; };
$db = new mysqli($g('host'), $g('user'), $g('password'), $g('db'));
$db->set_charset('utf8mb4');
$p = $g('dbprefix');

$res = $db->query("SELECT id, alias, title, introtext FROM {$p}content
                   WHERE state = 1 AND introtext LIKE '%hero-img%' ORDER BY id");
$n = 0; $skipped = 0; $bytes = 0;
$stmt = $db->prepare("UPDATE {$p}content SET introtext = ? WHERE id = ?");
while ($row = $res->fetch_assoc()) {
    $hero = 'images/hero/' . $row['alias'] . '.webp';
    if (!is_file($root . '/' . $hero)) { $skipped++; continue; }

    $new = preg_replace_callback(
        '#(<div class="[^"]*hero-img[^"]*">\s*<img\b[^>]*src=")([^"]+)("[^>]*>)#i',
        function ($m) use ($hero) {          // $m[2] — старый src (исходный файл), не нужен
            $rest = $m[3];                   // начинается с закрывающей кавычки src
            if (strpos($rest, 'loading=') === false) {
                $rest = '" loading="lazy" decoding="async"' . substr($rest, 1);
            }
            return $m[1] . '/' . $hero . $rest;
        },
        $row['introtext'], 1, $cnt
    );
    if (!$cnt || $new === null || $new === $row['introtext']) { $skipped++; continue; }
    if ($dry) { echo "  (dry) {$row['alias']}: → /$hero\n"; $n++; continue; }
    $stmt->bind_param('si', $new, $row['id']);
    $stmt->execute();
    $n++;
}
echo ($dry ? '(dry) ' : '') . "переписано картинок шапки: $n | пропущено: $skipped\n";

if (!$dry) {
    foreach (glob($root . '/cache/*', GLOB_ONLYDIR) ?: [] as $d) {
        array_map('unlink', glob($d . '/*.{php,js,css,html}', GLOB_BRACE) ?: []);
    }
    echo "кэш сброшен\n";
}
