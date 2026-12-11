<?php
// _menutree.php [site_root] — корни меню и число пунктов (для скриптов меню)
chdir($argv[1] ?? '/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
$m->set_charset('utf8mb4');
$p = $c->dbprefix;
$r = $m->query("SELECT mt.menutype, mt.title, m.id, m.title root_title, m.path,
                (SELECT COUNT(*) FROM {$p}menu x WHERE x.menutype=mt.menutype) n
                FROM {$p}menu_types mt LEFT JOIN {$p}menu m ON m.menutype=mt.menutype AND m.parent_id=0
                ORDER BY mt.menutype");
while ($row = $r->fetch_assoc()) {
    echo implode(' | ', [$row['menutype'], $row['title'], 'root=' . $row['id'],
                         'path=' . $row['path'], 'пунктов=' . $row['n']]), PHP_EOL;
}
