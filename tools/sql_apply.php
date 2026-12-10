<?php
// применить файл SQL (по одному стейтменту в строке) к базе сайта из configuration.php
chdir($argv[2]);
require 'configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
if ($m->connect_error) { fwrite(STDERR, 'ERR ' . $m->connect_error . PHP_EOL); exit(1); }
$m->set_charset('utf8mb4');
$fh = fopen($argv[1], 'rb');
$ok = $bad = 0;
while (($line = fgets($fh)) !== false) {
    $sql = trim($line);
    if ($sql === '' || $sql[0] === '-' || $sql[0] === '#') continue;
    if ($m->query($sql)) { $ok++; }
    else { $bad++; fwrite(STDERR, 'SQLERR ' . $m->error . ' :: ' . substr($sql, 0, 120) . PHP_EOL); }
}
fclose($fh);
echo "выполнено: $ok | ошибок: $bad" . PHP_EOL;
