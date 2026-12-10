<?php
/**
 * dump_old_articles.php — выгрузить статьи старого сайта в JSON (для переноса в новый).
 * Запуск: php /tmp/dump_old_articles.php <site_root> <catid> [--with-fulltext]
 */
$root = rtrim($argv[1] ?? '', '/');
$cat  = (int) ($argv[2] ?? 0);
$full = in_array('--with-fulltext', $argv, true);
$cfg = file_get_contents($root . '/configuration.php');
$g = function ($n) use ($cfg) { return preg_match('/\$' . $n . "\s*=\s*'([^']*)'/", $cfg, $m) ? $m[1] : ''; };
$db = new mysqli($g('host'), $g('user'), $g('password'), $g('db'));
if ($db->connect_error) { fwrite(STDERR, 'БД: ' . $db->connect_error . "\n"); exit(1); }
$db->set_charset('utf8mb4');
$p = $g('dbprefix');

$cols = "id, title, alias, catid, introtext" . ($full ? ", `fulltext`" : "") . ", created, publish_up, images, metadesc, hits, state";
$res = $db->query("SELECT $cols FROM {$p}content WHERE catid = $cat AND state = 1 ORDER BY created DESC");
$out = [];
while ($r = $res->fetch_assoc()) { $out[] = $r; }
echo json_encode($out, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
