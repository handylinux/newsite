<?php
// _body.php <id> [site_root] — выгрузить статью в JSON (для просмотра разметки)
chdir($argv[2] ?? '/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
$m->set_charset('utf8mb4');
$r = $m->query('SELECT id, catid, alias, title, introtext, `fulltext`, images, attribs, state, access, language, created, metadesc, metakey, publish_up, publish_down, featured FROM ' . $c->dbprefix . "content WHERE id=" . (int)$argv[1]);
$row = $r->fetch_assoc();
echo json_encode($row, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
