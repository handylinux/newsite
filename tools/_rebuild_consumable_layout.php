<?php
/**
 * _rebuild_consumable_layout.php — пересборка вёрстки статьи расходника по канону.
 *
 * Канон (3 блока, как в правилах):
 *   1) <div class="row"><div class="col-12"><h2 id="own-title" class="page-title">T</h2></div></div>
 *   2) <div class="row">
 *        <div class="col-12 col-lg-6 hero-img"><img …></div>
 *        <div class="col-12 col-lg-6"> <p class="descr">…</p> </div>
 *      </div>
 *   3) <div class="note-block">…</div>                       (если есть)
 *   4) <div class="row"><div class="col-12"><div class="tbl-scroll">…</div></div></div>
 *
 * Скрипт берёт из текущего текста картинку, абзацы описания, врезку и таблицу
 * и собирает файл заново — независимо от того, что с вложенностью случилось раньше.
 *
 * Запуск: php tools/_rebuild_consumable_layout.php [--dry] [--apply]
 */
chdir('/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
if ($m->connect_error) { fwrite(STDERR, 'ERR ' . $m->connect_error . PHP_EOL); exit(1); }
$m->set_charset('utf8mb4');
$dry = !in_array('--apply', $argv, true);

$r = $m->query("SELECT id, title, introtext FROM jos_content WHERE catid IN (50,51,52) AND state=1 ORDER BY id");
$st = $m->prepare('UPDATE jos_content SET introtext=? WHERE id=?');
$ok = 0; $bad = [];

while ($x = $r->fetch_assoc()) {
    $t = $x['introtext'];

    // 1. картинка
    if (!preg_match('#<div class="col-12 col-lg-6[^"]*hero-img[^"]*">\s*(<img[^>]*>)\s*</div>#i', $t, $mi)) {
        $bad[] = $x['id'] . ' (нет картинки)'; continue;
    }
    $img = $mi[1];

    // 2. врезка целиком
    $nb = '';
    if (preg_match('#<div class="note-block">.*?</div>#si', $t, $mn)) { $nb = trim($mn[0]); }

    // 3. таблица
    if (!preg_match('#<table\b.*?</table>#si', $t, $mt)) { $bad[] = $x['id'] . ' (нет таблицы)'; continue; }
    $table = $mt[0];

    // 4. абзацы описания: вне врезки и вне таблицы, только <p class="descr">
    $withoutNb = $nb === '' ? $t : str_replace($nb, '', $t);
    preg_match_all('#<div class="col-12 col-lg-6">(.*?)</div>\s*</div>#si', $withoutNb, $mc);
    $descrHtml = $mc[1][0] ?? '';
    preg_match_all('#<p class="descr">.*?</p>#si', $descrHtml, $mp);
    $paras = array_map('trim', $mp[0]);
    if (!$paras) { $bad[] = $x['id'] . ' (нет абзацев)'; continue; }

    $h = '<div class="catalog"><div class="container">' . "\n";
    $h .= '<div class="row"><div class="col-12"><h2 id="own-title" class="page-title">'
        . htmlspecialchars($x['title'], ENT_QUOTES, 'UTF-8', false) . '</h2></div></div>' . "\n";
    $h .= "<div class=\"row\">\n";
    $h .= '<div class="col-12 col-lg-6 hero-img">' . $img . "</div>\n";
    $h .= "<div class=\"col-12 col-lg-6\">\n" . implode("\n", $paras) . "\n</div></div>\n";
    if ($nb !== '') { $h .= $nb . "\n"; }
    $h .= "<div class=\"row\"><div class=\"col-12\">\n<div class=\"tbl-scroll\">" . $table . "</div>\n</div></div>\n";
    $h .= "</div></div>\n";

    $ok++;
    if (!$dry) { $st->bind_param('si', $h, $x['id']); $st->execute(); }
}

echo ($dry ? '[dry] ' : '[apply] ') . "собрано по канону: $ok\n";
if ($bad) { echo "проблемные: " . implode(', ', $bad) . "\n"; }
