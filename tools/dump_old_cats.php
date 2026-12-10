<?php
/** dump_old_cats.php — старый сайт: id категории → path (для переписывания ссылок view=category). */
$root = rtrim($argv[1] ?? '', '/');
$cfg = file_get_contents($root . '/configuration.php');
$g = function ($n) use ($cfg) { return preg_match('/\$' . $n . "\s*=\s*'([^']*)'/", $cfg, $m) ? $m[1] : ''; };
$db = new mysqli($g('host'), $g('user'), $g('password'), $g('db'));
$db->set_charset('utf8mb4');
$p = $g('dbprefix');
$res = $db->query("SELECT id, path, title FROM {$p}categories WHERE extension = 'com_content'");
$out = [];
while ($r = $res->fetch_assoc()) { $out[(int) $r['id']] = ['path' => $r['path'], 'title' => $r['title']]; }
echo json_encode($out, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
