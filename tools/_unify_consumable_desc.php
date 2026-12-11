<?php
/**
 * _unify_consumable_desc.php — привести блок «картинка + описание» в статьях
 * расходников (категории 50/51/52) к единой вёрстке каталога.
 *
 * Было (мой самодельный блок):
 *   <div class="row"><div class="col-12">
 *   <div class="consumable-desc">
 *     <div class="consumable-desc__art"><img …></div>
 *     <div class="consumable-desc__body"><p>…</p><p class="consumable-desc__use"><b>…</b> …</p></div>
 *   </div>
 *   <div class="tbl-scroll">…
 *
 * Стало (как в еде/оружии/броне/ориджинах):
 *   <div class="row">
 *   <div class="col-12 col-lg-5 hero-img"><img alt="…" src="…" loading="lazy" decoding="async"></div>
 *   <div class="col-12 col-lg-7">
 *   <p class="descr">…</p>
 *   </div></div>
 *   <div class="note-block"><p class="descr"><b>Применение:</b> …</p></div>
 *   <div class="row"><div class="col-12"><div class="tbl-scroll">…
 *
 * Запуск: php tools/_unify_consumable_desc.php [--dry] [--apply]
 */
chdir('/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
if ($m->connect_error) { fwrite(STDERR, 'ERR ' . $m->connect_error . PHP_EOL); exit(1); }
$m->set_charset('utf8mb4');

$dry = in_array('--dry', $argv, true) || !in_array('--apply', $argv, true);

/** Разбор старого блока → новая разметка. Возвращает [новый_html, сколько_правок] */
function convert(string $t, array &$log, int $id): ?string
{
    $b = strpos($t, '<div class="consumable-desc">');
    if ($b === false) { return null; }
    $tbl = strpos($t, '<div class="tbl-scroll">', $b);
    if ($tbl === false) { return null; }

    $block = substr($t, $b, $tbl - $b);

    // картинка
    if (!preg_match('#<img[^>]*src="([^"]+)"[^>]*>#i', $block, $mi)) {
        $log[] = "  $id: нет <img> в блоке — пропуск";
        return null;
    }
    $src = $mi[1];
    $alt = preg_match('#alt="([^"]*)"#i', $mi[0], $ma) ? $ma[1] : '';

    // абзацы
    preg_match_all('#<p([^>]*)>(.*?)</p>#si', $block, $mp, PREG_SET_ORDER);
    if (!$mp) { $log[] = "  $id: нет абзацев — пропуск"; return null; }

    $paras = $uses = [];
    foreach ($mp as $p) {
        $attrs = $p[1]; $text = trim($p[2]);
        if ($text === '') { continue; }
        if (strpos($attrs, 'consumable-desc__use') !== false) { $uses[] = $text; }
        else { $paras[] = $text; }
    }
    if (!$paras && !$uses) { $log[] = "  $id: пустой текст — пропуск"; return null; }

    // сборка
    $h  = "<div class=\"row\">\n";
    $h .= '<div class="col-12 col-lg-5 hero-img"><img alt="' . $alt . '" src="' . $src
        . '" loading="lazy" decoding="async"></div>' . "\n";
    $h .= "<div class=\"col-12 col-lg-7\">\n";
    foreach ($paras as $p) { $h .= '<p class="descr">' . $p . "</p>\n"; }
    $h .= "</div></div>\n";
    if ($uses) {
        $h .= '<div class="note-block">';
        foreach ($uses as $u) { $h .= '<p class="descr">' . $u . '</p>'; }
        $h .= "</div>\n";
    }

    // вставляем перед открывающим row таблицы, старый блок вырезаем
    $before = substr($t, 0, $b);
    // убрать осиротевший <div class="row"><div class="col-12"> перед блоком
    $before = preg_replace('#<div class="row"><div class="col-12">\s*$#', '', $before);
    $after  = substr($t, $tbl);

    $log[] = sprintf("  %d: абзацев %d, применение %d, img %s", $id, count($paras), count($uses), basename($src));

    return $before . $h . "<div class=\"row\"><div class=\"col-12\">\n" . $after;
}

$r = $m->query("SELECT id, catid, alias, introtext FROM jos_content WHERE catid IN (50,51,52) AND state=1 ORDER BY catid,id");
$log = []; $ok = 0; $skip = 0;
while ($x = $r->fetch_assoc()) {
    $new = convert($x['introtext'], $log, (int) $x['id']);
    if ($new === null) { $skip++; continue; }
    $ok++;
    if (!$dry) {
        $st = $m->prepare('UPDATE jos_content SET introtext=? WHERE id=?');
        $st->bind_param('si', $new, $x['id']);
        $st->execute();
    }
}
echo implode("\n", $log), "\n";
echo ($dry ? '[dry] ' : '[apply] ') . "готово к правке: $ok, пропущено: $skip\n";
if (!$dry) { echo "кэш чистим отдельно\n"; }
