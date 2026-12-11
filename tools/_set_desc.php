<?php
// Вставить/переписать блок «Описание» в статьях расходников.
//   php /tmp/_set_desc.php <desc.json> [корень сайта]
// desc.json: {"<id статьи>": "<html блока>", ...}
chdir($argv[2] ?? '/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
if ($m->connect_error) { fwrite(STDERR, 'ERR ' . $m->connect_error . PHP_EOL); exit(1); }
$m->set_charset('utf8mb4');
$data = json_decode(file_get_contents($argv[1]), true);
if (!is_array($data)) { fwrite(STDERR, 'ERR нет данных' . PHP_EOL); exit(1); }
$done = 0; $skip = []; $noslot = [];
$upd = $m->prepare('UPDATE jos_content SET introtext = ?, modified = NOW() WHERE id = ?');
foreach ($data as $id => $block) {
    $id = (int)$id;
    $r = $m->query('SELECT introtext FROM jos_content WHERE id = ' . $id);
    if (!$r || !$row = $r->fetch_row()) { $skip[] = $id; continue; }
    $t = $row[0];
    $clean = preg_replace('#<div class="consumable-desc">.*?</div></div>#s', '', $t, 1);
    if ($clean === null) { $clean = $t; }
    if (strpos($clean, '<div class="tbl-scroll">') === false) { $noslot[] = $id; continue; }
    $new = preg_replace('#<div class="tbl-scroll">#', $block . '<div class="tbl-scroll">', $clean, 1);
    $upd->bind_param('si', $new, $id);
    if (!$upd->execute()) { fwrite(STDERR, 'SQLERR ' . $id . ': ' . $upd->error . PHP_EOL); exit(1); }
    $done++;
}
echo 'обновлено: ' . $done . PHP_EOL;
if ($skip)    echo 'нет статьи: ' . implode(',', $skip) . PHP_EOL;
if ($noslot)  echo 'нет места под таблицу: ' . implode(',', $noslot) . PHP_EOL;
