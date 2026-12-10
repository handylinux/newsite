<?php
/**
 * restore_armor_layout.php — вернуть статьям брони исходную раскладку и вписать картинку.
 *
 * Раскладка (как у всех статей брони):
 *   <div class="row">
 *     <div class="col-12 col-lg-5 hero-img">[<img src="/images/hero/<алиас>.webp">]</div>
 *     <div class="col-12 col-lg-7">
 *       <div class="sec-block"><h3 class="sec">Стандартный комплект</h3>…
 *       <div class="row"> … карточки частей (md-6: 2x2) … </div>
 *     </div>
 *   </div>
 *
 * Скрипт отменяет то, что делал tools/drop_empty_hero.php (убирал колонку шапки,
 * ставил три части в ряд по md-4 и удалял пустую ячейку 2x2), и вписывает картинку
 * в шапку, если для статьи она уже сгенерирована (images/hero/<алиас>.webp).
 *
 * Логика по каждой статье:
 *   • нет колонки hero-img  → добавляем (с картинкой, если файл есть);
 *   • есть md-4             → возвращаем md-6;
 *   • ровно 3 карточки частей и нет пустой ячейки → возвращаем пустую ячейку 2x2
 *     (у 4-частевых комплектов — ШЛЕМ/ТЕЛО/РУКИ/НОГИ — её и не было).
 *
 * Запуск: php /tmp/restore_armor_layout.php <site_root> [--dry]
 */
$root = rtrim($argv[1] ?? '', '/');
$dry = in_array('--dry', $argv, true);

$cfg = file_get_contents($root . '/configuration.php');
$g = function ($n) use ($cfg) { return preg_match('/\$' . $n . "\s*=\s*'([^']*)'/", $cfg, $m) ? $m[1] : ''; };
$db = new mysqli($g('host'), $g('user'), $g('password'), $g('db'));
$db->set_charset('utf8mb4');
$p = $g('dbprefix');

$res = $db->query("SELECT id, alias, title, introtext FROM {$p}content
                   WHERE state = 1 AND introtext LIKE '%part-cell%' ORDER BY id");
$upd = $db->prepare("UPDATE {$p}content SET introtext = ? WHERE id = ?");
$done = [];
while ($row = $res->fetch_assoc()) {
    $t = $row['introtext'];
    $steps = [];

    // 1) части: md-4 → md-6
    $t = str_replace('col-12 col-md-4 part-cell', 'col-12 col-md-6 part-cell', $t, $c1);
    if ($c1) { $steps[] = "md6×$c1"; }

    // 2) сколько карточек частей и есть ли пустая ячейка
    $parts = preg_match_all('#<div class="col-12 col-md-6 part-cell">#i', $t);
    $hasEmpty = (bool) preg_match('#part-cell part-empty#i', $t);
    if ($parts === 3 && !$hasEmpty) {
        $t = preg_replace(
            '#(<div class="row">\s*)(<div class="col-12 col-md-6 part-cell">)#i',
            '$1<div class="col-12 col-md-6 part-cell part-empty"><!-- пустая ячейка сетки 2x2 --></div>$2',
            $t, 1, $c2
        );
        if ($c2) { $steps[] = 'пустая ячейка'; }
    }

    // 3) колонка шапки: добавляем, если её нет
    $hasHero = (bool) preg_match('#hero-img"#i', $t);
    if (!$hasHero) {
        $t = preg_replace(
            '#<div class="row">(\s*)<div class="col-12">(\s*<div class="sec-block"><h3 class="sec">Стандартный комплект)#i',
            '<div class="row">$1<div class="col-12 col-lg-5 hero-img"></div>$1<div class="col-12 col-lg-7">$2',
            $t, 1, $c3
        );
        if ($c3) { $steps[] = 'колонка шапки'; }
    }

    // 4) картинка в пустую шапку
    $heroFile = 'images/hero/' . $row['alias'] . '.webp';
    if (preg_match('#<div class="col-12 col-lg-5 hero-img">\s*</div>#i', $t) && is_file($root . '/' . $heroFile)) {
        $img = '<img alt="' . htmlspecialchars($row['title'], ENT_QUOTES, 'UTF-8')
             . '" src="/' . $heroFile . '" loading="lazy" decoding="async">';
        $t = preg_replace('#<div class="col-12 col-lg-5 hero-img">\s*</div>#i',
                          '<div class="col-12 col-lg-5 hero-img">' . $img . '</div>', $t, 1, $c4);
        if ($c4) { $steps[] = '+картинка'; }
    }

    if (!$steps) { continue; }
    if ($dry) { echo sprintf("  (dry) %-32s %s\n", $row['alias'], implode(', ', $steps)); $done[] = $row['alias']; continue; }
    $upd->bind_param('si', $t, $row['id']);
    $upd->execute();
    $done[] = $row['alias'];
}
echo ($dry ? '(dry) ' : '') . 'статей брони: ' . count($done) . "\n";
if (!$dry && $done) {
    foreach (glob($root . '/cache/*', GLOB_ONLYDIR) ?: [] as $d) { array_map('unlink', glob($d . '/*.{php,js,css,jpg,html}', GLOB_BRACE) ?: []); }
    echo "кэш сброшен\n";
}
