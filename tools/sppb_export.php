<?php
// выгрузить страницы SPPB старого сайта в gzip-JSONL: {"id":N,"content":"<base64>"}
chdir($argv[2] ?? '/home/c54016/fallout-2d20.ru/www');
require 'configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
if ($m->connect_error) { fwrite(STDERR, 'ERR ' . $m->connect_error . PHP_EOL); exit(1); }
$m->set_charset('utf8mb4');
$r = $m->query("SELECT id, version, content FROM {$c->dbprefix}sppagebuilder WHERE LENGTH(IFNULL(content,''))>2 ORDER BY id");
$out = gzopen($argv[1], 'wb9');
$n = 0;
while ($row = $r->fetch_assoc()) {
    gzwrite($out, json_encode(['id' => (int)$row['id'], 'version' => $row['version'],
                               'content' => base64_encode($row['content'])], JSON_UNESCAPED_UNICODE) . "\n");
    $n++;
}
gzclose($out);
echo $n, ' страниц выгружено в ', $argv[1], PHP_EOL;
