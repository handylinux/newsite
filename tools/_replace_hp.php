<?php
// _replace_hp.php [--dry] [site_root]
// Замена обозначения здоровья «HP» на «ОЗ» по всему сайту.
// Только отдельное слово HP (регистрозависимо): «php», «http», «hp» внутри слов не трогаем.
chdir($argv[2] ?? ($argv[1] === '--dry' ? ($argv[2] ?? '/home/c54016/fallout2d20.na4u.ru/www') : '/home/c54016/fallout2d20.na4u.ru/www'));
require 'configuration.php';
$C = new JConfig();
$m = new mysqli($C->host, $C->user, $C->password, $C->db);
if ($m->connect_error) { fwrite(STDERR, 'БД: ' . $m->connect_error . PHP_EOL); exit(1); }
$m->set_charset('utf8mb4');
$p = $C->dbprefix;
$dry = in_array('--dry', $argv, true);
$re  = '/\bHP\b/u';

$total = 0; $arts = 0;
$r = $m->query("SELECT id, title, introtext, `fulltext` FROM {$p}content WHERE introtext LIKE '%HP%' OR `fulltext` LIKE '%HP%'");
$upd = $m->prepare("UPDATE {$p}content SET introtext = ?, `fulltext` = ?, modified = NOW() WHERE id = ?");
while ($row = $r->fetch_assoc()) {
    $a = preg_replace($re, 'ОЗ', $row['introtext'], -1, $n1);
    $b = preg_replace($re, 'ОЗ', (string)$row['fulltext'], -1, $n2);
    if ($n1 + $n2 === 0) continue;
    $arts++; $total += $n1 + $n2;
    echo ($dry ? '(dry) ' : '') . $row['id'] . ' ' . $row['title'] . ' — ' . ($n1 + $n2) . PHP_EOL;
    if (!$dry) { $upd->bind_param('ssi', $a, $b, $row['id']); $upd->execute(); }
}
echo 'статей: ' . $arts . ', замен: ' . $total . PHP_EOL;

// поля карточек
$f = 0; $fa = 0;
$r = $m->query("SELECT item_id, field_id, value FROM {$p}fields_values WHERE value LIKE '%HP%'");
$upf = $m->prepare("UPDATE {$p}fields_values SET value = ? WHERE item_id = ? AND field_id = ?");
while ($row = $r->fetch_assoc()) {
    $v = preg_replace($re, 'ОЗ', $row['value'], -1, $n);
    if (!$n) continue;
    $fa++; $f += $n;
    echo ($dry ? '(dry) ' : '') . 'поле: статья ' . $row['item_id'] . ', поле ' . $row['field_id'] . ' — ' . $v . PHP_EOL;
    if (!$dry) { $upf->bind_param('sii', $v, $row['item_id'], $row['field_id']); $upf->execute(); }
}
echo 'полей: ' . $fa . ', замен: ' . $f . PHP_EOL;
if (!$dry) { shell_exec('rm -rf ' . getcwd() . '/cache/com_content/*'); echo "кэш сброшен" . PHP_EOL; }
