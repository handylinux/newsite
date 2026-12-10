<?php
/**
 * dump_articles_map.php — карта материалов нового сайта: (catid, alias) → id.
 * Нужна потому, что REST API Joomla не отдаёт catid в списке статей, и поиск
 * «есть ли уже материал с таким алиасом в категории» по API ненадёжен.
 *
 * Запуск: php /tmp/dump_articles_map.php <site_root> > datacache/articles-map.json
 */
$root = rtrim($argv[1] ?? '', '/');
$cfg = file_get_contents($root . '/configuration.php');
$g = function ($n) use ($cfg) { return preg_match('/\$' . $n . "\s*=\s*'([^']*)'/", $cfg, $m) ? $m[1] : ''; };
$db = new mysqli($g('host'), $g('user'), $g('password'), $g('db'));
$db->set_charset('utf8mb4');
$p = $g('dbprefix');
$res = $db->query("SELECT id, catid, alias, title, state FROM {$p}content");
$out = [];
while ($r = $res->fetch_assoc()) { $out[] = $r; }
echo json_encode($out, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
