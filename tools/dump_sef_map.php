<?php
/**
 * dump_sef_map.php — карта «алиас/ид статьи → SEF-путь» нового сайта.
 *
 * Joomla строит адрес материала от пункта меню его категории, поэтому путь берём
 * так: если у категории есть пункт меню (view=category|categories&id=N) — базой
 * служит путь этого пункта, иначе путь категории из jos_categories.path.
 *
 * Запуск: php /tmp/dump_sef_map.php <site_root> > datacache/sef-map.json
 */
$root = rtrim($argv[1] ?? '', '/');
$cfg = file_get_contents($root . '/configuration.php');
$g = function ($n) use ($cfg) { return preg_match('/\$' . $n . "\s*=\s*'([^']*)'/", $cfg, $m) ? $m[1] : ''; };
$db = new mysqli($g('host'), $g('user'), $g('password'), $g('db'));
$db->set_charset('utf8mb4');
$p = $g('dbprefix');

// catid → путь пункта меню (берём самый «глубокий» пункт, т.е. максимальный level)
$menu = [];
$r = $db->query("SELECT path, link, level FROM {$p}menu WHERE published = 1 AND client_id = 0 ORDER BY level");
while ($m = $r->fetch_assoc()) {
    if (preg_match('/view=categor(?:y|ies).*?[?&]id=(\d+)/', $m['link'], $mm)) {
        $menu[(int) $mm[1]] = $m['path'];
    }
}

$res = $db->query("SELECT a.id, a.alias, a.catid, c.path AS catpath
                   FROM {$p}content a JOIN {$p}categories c ON c.id = a.catid
                   WHERE a.state = 1 AND c.published = 1");
$out = ['by_alias' => [], 'by_id' => [], 'menu_base' => $menu];
while ($row = $res->fetch_assoc()) {
    $base = $menu[(int) $row['catid']] ?? $row['catpath'];
    $path = '/' . trim($base, '/') . '/' . $row['alias'];
    $out['by_alias'][$row['alias']] = $path;
    $out['by_id'][(int) $row['id']] = $path;
}
echo json_encode($out, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
