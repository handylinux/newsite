<?php
// _clear_fields.php [--apply] [site_root]
// Служебные поля карточек (f2_*) на сайте не нужны: их читает приложение, а не витрина.
// Скрипт выгружает значения в JSON-бэкап и (с --apply) удаляет их у расходников.
// Бэкап: /tmp/f2_fields_backup.json — забирать через tools/server.sh get
$apply = in_array('--apply', $argv, true);
$rootArg = '/home/c54016/fallout2d20.na4u.ru/www';
foreach (array_slice($argv, 1) as $a) { if ($a !== '--apply' && is_dir($a)) { $rootArg = $a; } }
chdir($rootArg);
require 'configuration.php';
$C = new JConfig();
$m = new mysqli($C->host, $C->user, $C->password, $C->db);
if ($m->connect_error) { fwrite(STDERR, 'БД: ' . $m->connect_error . PHP_EOL); exit(1); }
$m->set_charset('utf8mb4');
$p = $C->dbprefix;
$cats = '30,50,51,52';

$r = $m->query("SELECT fv.item_id, c.catid, c.alias, f.name, fv.value
                FROM {$p}fields_values fv
                JOIN {$p}fields f ON f.id = fv.field_id
                JOIN {$p}content c ON c.id = fv.item_id
                WHERE c.catid IN ($cats) ORDER BY fv.item_id, fv.field_id");
$dump = [];
while ($row = $r->fetch_assoc()) { $dump[] = $row; }
file_put_contents('/tmp/f2_fields_backup.json', json_encode($dump, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT));
echo 'выгружено значений: ' . count($dump) . ' → /tmp/f2_fields_backup.json' . PHP_EOL;

if (!$apply) { echo '(dry) удаление не выполнялось' . PHP_EOL; exit(0); }
$m->query("DELETE fv FROM {$p}fields_values fv JOIN {$p}content c ON c.id = fv.item_id WHERE c.catid IN ($cats)");
echo 'удалено значений: ' . $m->affected_rows . PHP_EOL;
$m->query("UPDATE {$p}content SET modified = NOW() WHERE catid IN ($cats)");
shell_exec('rm -rf ' . getcwd() . '/cache/com_content/*');
echo "кэш сброшен" . PHP_EOL;
