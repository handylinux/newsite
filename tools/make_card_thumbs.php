<?php
/**
 * make_card_thumbs.php — превью картинок каталога.
 *
 * Зачем: страницы-каталоги держат фото внутри статьи в исходном размере
 * (PNG по 1.5 МБ, webp по 200 КБ), и витрина из 76 карточек тянет десятки мегабайт.
 * Скрипт делает два производных размера через ImageMagick:
 *
 *   images/cards/<алиас>.webp  — 240 px по длинной стороне, для карточки витрины
 *   images/hero/<алиас>.webp   — 560 px, для шапки статьи (можно ставить в srcset)
 *
 * Исходники не трогаются: полный размер остаётся в статье как запасной источник.
 *
 * Запуск:
 *   php /tmp/make_card_thumbs.php <site_root> [--cats 30,10,11,12] [--dry]
 *   (без --cats обрабатываются все опубликованные материалы, у которых в introtext
 *    есть <img src="/images/...">)
 */
$root = rtrim($argv[1] ?? '', '/');
$dry  = in_array('--dry', $argv, true);
$cats = null;
foreach ($argv as $i => $a) {
    if ($a === '--cats') { $cats = array_map('intval', explode(',', $argv[$i + 1] ?? '')); }
}
if (!$root || !is_file($root . '/configuration.php')) {
    fwrite(STDERR, "usage: php make_card_thumbs.php <site_root> [--cats 30,10] [--dry]\n");
    exit(1);
}

const SIZES = [ ['images/cards', 320, 82], ['images/hero', 640, 84] ];  // карточка 320 px — хватает и для retina

foreach (SIZES as [$dir]) {
    if (!is_dir($root . '/' . $dir) && !$dry) { mkdir($root . '/' . $dir, 0775, true); }
}

$cfg = file_get_contents($root . '/configuration.php');
$g = function ($n) use ($cfg) { return preg_match('/\$' . $n . "\s*=\s*'([^']*)'/", $cfg, $m) ? $m[1] : ''; };
$db = new mysqli($g('host'), $g('user'), $g('password'), $g('db'));
$db->set_charset('utf8mb4');
$p = $g('dbprefix');

$where = "state = 1 AND introtext LIKE '%<img%'";
if ($cats) { $where .= " AND catid IN (" . implode(',', $cats) . ")"; }
$res = $db->query("SELECT id, alias, catid, introtext FROM {$p}content WHERE $where ORDER BY catid, id");

$done = 0; $skip = 0; $missing = 0; $bytes = 0;
$made = [];
while ($row = $res->fetch_assoc()) {
    // src бывает и «/images/…», и относительным «images/…» (старые разделы оружия)
    if (!preg_match('#<img[^>]+src="((?:/)?images/[^"]+)"#i', $row['introtext'], $m)) { $skip++; continue; }
    $srcRel = '/' . ltrim($m[1], '/');
    $src = $root . $srcRel;
    if (!is_file($src)) { $missing++; continue; }

    foreach (SIZES as [$dir, $size, $q]) {
        $outRel = $dir . '/' . $row['alias'] . '.webp';
        $out = $root . '/' . $outRel;
        $fresh = is_file($out) && filemtime($out) >= filemtime($src);
        if ($fresh) { continue; }
        if ($dry) { echo "  (dry) $outRel ← $srcRel\n"; continue; }
        $cmd = sprintf('convert %s -auto-orient -resize %dx%d\\> -strip -quality %d %s 2>&1',
            escapeshellarg($src), $size, $size, $q, escapeshellarg($out));
        exec($cmd, $o, $rc);
        if ($rc !== 0) { fwrite(STDERR, "  ! $outRel: " . implode(' ', $o) . "\n"); continue; }
        $bytes += filesize($out);
        $made[] = [$outRel, filesize($out)];
    }
    $done++;
}

usort($made, fn($a, $b) => $b[1] <=> $a[1]);
echo "материалов с картинкой: $done | без картинки: $skip | файла нет на диске: $missing\n";
echo 'создано файлов: ' . count($made) . ', суммарно ' . round($bytes / 1024) . " КБ\n";
foreach (array_slice($made, 0, 8) as [$f, $b]) { printf("  %7.1f КБ  %s\n", $b / 1024, $f); }
