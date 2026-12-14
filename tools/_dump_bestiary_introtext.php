<?php
/**
 * Дамп текстов статей бестиария перед правкой — для отката.
 * Печатает в stdout SQL: UPDATE ... SET introtext = '<старое>' WHERE id = N;
 */
$root = '/home/c54016/fallout2d20.na4u.ru/www';
require $root . '/configuration.php';
$cfg = new JConfig();
$db = new mysqli($cfg->host, $cfg->user, $cfg->password, $cfg->db, 3306);
$db->set_charset('utf8mb4');
$pfx = $cfg->dbprefix;

$cats = [];
$res = $db->query("SELECT id, path FROM {$pfx}categories WHERE extension='com_content'");
while ($r = $res->fetch_assoc()) {
    if ($r['path'] === 'bestiarij' || strpos($r['path'], 'bestiarij/') === 0) {
        $cats[] = (int) $r['id'];
    }
}
$ids = implode(',', $cats);

echo "-- Дамп introtext статей бестиария, " . date('Y-m-d H:i:s') . "\n";
echo "-- Откат: mysql < этот_файл\n\n";
$res = $db->query("SELECT id, alias, title, introtext FROM {$pfx}content WHERE catid IN ($ids) ORDER BY id");
$n = 0;
while ($a = $res->fetch_assoc()) {
    $esc = str_replace(["\\", "'"], ["\\\\", "\\'"], (string) $a['introtext']);
    echo "-- #{$a['id']} {$a['title']}\n";
    echo "UPDATE {$pfx}content SET introtext = '{$esc}' WHERE id = {$a['id']};\n\n";
    $n++;
}
fwrite(STDERR, "строк: $n\n");
