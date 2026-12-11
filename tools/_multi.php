<?php
// Выполнить .sql-файл (несколько запросов) на базе сайта.
//   php /tmp/_multi.php <путь к .sql> [корень сайта]
chdir($argv[2] ?? '/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
if ($m->connect_error) { fwrite(STDERR, 'ERR ' . $m->connect_error . PHP_EOL); exit(1); }
$m->set_charset('utf8mb4');
$sql = file_get_contents($argv[1]);
if ($sql === false) { fwrite(STDERR, 'ERR нет файла ' . $argv[1] . PHP_EOL); exit(1); }
if (!$m->multi_query($sql)) { fwrite(STDERR, 'SQLERR ' . $m->error . PHP_EOL); exit(1); }
$n = 0; $bad = 0;
do {
    if ($r = $m->store_result()) { $r->free(); }
    $n++;
    if ($m->errno) { $bad++; fwrite(STDERR, 'SQLERR запрос ' . $n . ': ' . $m->error . PHP_EOL); }
} while ($m->more_results() && $m->next_result());
echo 'запросов: ' . $n . ', ошибок: ' . $bad . PHP_EOL;
exit($bad ? 1 : 0);
