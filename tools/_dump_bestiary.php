<?php
/**
 * _dump_bestiary.php — выгрузка существ бестиария в JSON для разбора локально.
 * Использование: php /tmp/_dump_bestiary.php /путь/к/www > bestiary.json
 */
$root = $argv[1] ?? '/home/c54016/fallout2d20.na4u.ru/www';
$cfg = $root . '/configuration.php';
if (!is_file($cfg)) { fwrite(STDERR, "нет configuration.php: $cfg\n"); exit(1); }
require_once $cfg;
$c = new JConfig();
$db = new mysqli($c->host, $c->user, $c->password, $c->db, 3306);
$db->set_charset('utf8mb4');
$sql = "SELECT id, catid, alias, title, introtext FROM jos_content
        WHERE catid IN (10,11,12) AND state = 1 ORDER BY catid, id";
$res = $db->query($sql);
$out = [];
while ($row = $res->fetch_assoc()) {
    $out[] = $row;
}
echo json_encode($out, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT);
