<?php
// помощник: выполнить SQL на сайте, креды брать из configuration.php
chdir($argv[2] ?? '/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
if ($m->connect_error) { fwrite(STDERR, 'ERR ' . $m->connect_error . PHP_EOL); exit(1); }
$m->set_charset('utf8mb4');
$r = $m->query($argv[1]);
if (!$r) { fwrite(STDERR, 'SQLERR ' . $m->error . PHP_EOL); exit(1); }
if ($r === true) { echo 'OK', PHP_EOL; exit(0); }
while ($row = $r->fetch_row()) { echo implode(' | ', $row), PHP_EOL; }
