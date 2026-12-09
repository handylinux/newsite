<?php
/**
 * regen_thumbs.php — пересобрать превью карточки/шапки из ИСХОДНЫХ файлов.
 *
 * Нужен, когда статья уже ссылается на /images/hero/<алиас>.webp, а самого файла
 * нет (например, каталог превью пересоздавали). Соответствие «алиас статьи →
 * исходная картинка» лежит в JSON (его собирает tools/build_orig_images.py из
 * out/food, out/bestiary, out/weapons/weapons-images.json).
 *
 * Запуск: php /tmp/regen_thumbs.php <site_root> <map.json> [--dry]
 */
$root = rtrim($argv[1] ?? '', '/');
$mapFile = $argv[2] ?? '';
$dry = in_array('--dry', $argv, true);
if (!$root || !is_file($mapFile)) { fwrite(STDERR, "usage: php regen_thumbs.php <site_root> <map.json> [--dry]\n"); exit(1); }

$map = json_decode(file_get_contents($mapFile), true) ?: [];
const SIZES = [ ['images/cards', 320, 82], ['images/hero', 640, 84] ];
foreach (SIZES as [$dir]) { if (!is_dir($root . '/' . $dir) && !$dry) { mkdir($root . '/' . $dir, 0775, true); } }

$cfg = file_get_contents($root . '/configuration.php');
$g = function ($n) use ($cfg) { return preg_match('/\$' . $n . "\s*=\s*'([^']*)'/", $cfg, $m) ? $m[1] : ''; };
$db = new mysqli($g('host'), $g('user'), $g('password'), $g('db'));
$db->set_charset('utf8mb4');
$p = $g('dbprefix');

$res = $db->query("SELECT alias FROM {$p}content WHERE state = 1 AND introtext LIKE '%images/hero/%' ORDER BY alias");
$ok = 0; $noSrc = 0; $already = 0;
$missing = [];
while ($row = $res->fetch_assoc()) {
    $alias = $row['alias'];
    $heroRel = 'images/hero/' . $alias . '.webp';
    $cardRel = 'images/cards/' . $alias . '.webp';
    if (is_file($root . '/' . $heroRel) && is_file($root . '/' . $cardRel)) { $already++; continue; }
    // кандидаты по порядку: карта → портрет происхождения → папки разделов
    $cands = [];
    if (!empty($map[$alias])) { $cands[] = $map[$alias]; }
    foreach ([
        'images/origins/portraits/' . $alias . '.png',
        'images/origins/' . $alias . '.png',
        'images/weapons/' . $alias . '.webp',
        'images/weapons/' . $alias . '.png',
        'images/armor/' . $alias . '.webp',
        'images/armor/' . $alias . '.png',
    ] as $c) { $cands[] = $c; }
    $srcRel = null;
    foreach ($cands as $c) { if (is_file($root . '/' . ltrim($c, '/'))) { $srcRel = $c; break; } }
    if (!$srcRel) { $noSrc++; $missing[] = $alias; continue; }
    $src = $root . '/' . ltrim($srcRel, '/');
    foreach (SIZES as [$dir, $size, $q]) {
        $out = $root . '/' . $dir . '/' . $alias . '.webp';
        if (is_file($out)) { continue; }
        if ($dry) { echo "  (dry) $dir/$alias.webp ← $srcRel\n"; continue; }
        exec(sprintf('convert %s -auto-orient -resize %dx%d\\> -strip -quality %d %s 2>&1',
            escapeshellarg($src), $size, $size, $q, escapeshellarg($out)), $o, $rc);
        if ($rc !== 0) { fwrite(STDERR, "  ! $dir/$alias.webp\n"); }
    }
    $ok++;
}
echo ($dry ? '(dry) ' : '') . "дособрано: $ok | уже были: $already | без исходника: $noSrc\n";
foreach (array_slice($missing, 0, 15) as $m) { echo "   $m\n"; }
