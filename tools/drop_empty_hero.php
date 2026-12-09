<?php
/**
 * drop_empty_hero.php — если в статье шапка без картинки
 * (`<div class="col-12 col-lg-5 hero-img"></div>`), убрать пустую колонку и растянуть
 * соседнюю на всю ширину. Иначе половина страницы остаётся пустой (так у статей брони,
 * для которых картинок нет).
 *
 * Запуск: php /tmp/drop_empty_hero.php <site_root> [--dry] [--only <алиас>]
 */
$root = rtrim($argv[1] ?? '', '/');
$dry = in_array('--dry', $argv, true);
$only = null;
$i = array_search('--only', $argv, true);
if ($i !== false) { $only = $argv[$i + 1] ?? null; }

$cfg = file_get_contents($root . '/configuration.php');
$g = function ($n) use ($cfg) { return preg_match('/\$' . $n . "\s*=\s*'([^']*)'/", $cfg, $m) ? $m[1] : ''; };
$db = new mysqli($g('host'), $g('user'), $g('password'), $g('db'));
$db->set_charset('utf8mb4');
$p = $g('dbprefix');

$sql = "SELECT id, alias, introtext FROM {$p}content
        WHERE state = 1 AND (introtext LIKE '%hero-img\"></div>%' OR introtext LIKE '%part-empty%')"
        . ($only ? " AND alias = ?" : '');
$stmt = $db->prepare($sql);
if ($only) { $stmt->bind_param('s', $only); }
$stmt->execute();
$res = $stmt->get_result();

$upd = $db->prepare("UPDATE {$p}content SET introtext = ? WHERE id = ?");
$n = 0; $skip = 0;
while ($row = $res->fetch_assoc()) {
    $t = $row['introtext'];
    // 1) выкидываем пустую колонку шапки
    $new = preg_replace('#<div class="[^"]*hero-img[^"]*">\s*</div>#i', '', $t, 1, $c1);
    // 2) соседняя колонка (col-lg-7) — на всю ширину
    $new = preg_replace('#<div class="col-12 col-lg-7">#i', '<div class="col-12">', $new, 1, $c2);
    // 3) пустая ячейка «2x2» под картинку больше не нужна: три части встают в ряд
    $new = preg_replace('#<div class="col-12 col-md-6 part-cell part-empty">.*?</div>#is', '', $new, 1, $c3);
    if ($c3) { $new = str_replace('col-12 col-md-6 part-cell', 'col-12 col-md-4 part-cell', $new); }
    if (!$c1 && !$c3) { $skip++; continue; }      // идемпотентно: шапку уже убрали, ячейку — ещё нет
    if ($dry) { echo "  (dry) {$row['alias']}: колонка убрана\n"; $n++; continue; }
    $upd->bind_param('si', $new, $row['id']);
    $upd->execute();
    $n++;
}
echo ($dry ? '(dry) ' : '') . "статей: $n | без пустой шапки: $skip\n";
if (!$dry && $n) {
    foreach (glob($root . '/cache/*', GLOB_ONLYDIR) ?: [] as $d) { array_map('unlink', glob($d . '/*.{php,js,css,html}', GLOB_BRACE) ?: []); }
    echo "кэш сброшен\n";
}
