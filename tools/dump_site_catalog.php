<?php
/**
 * dump_site_catalog.php — выгрузка каталога НОВОГО сайта для индекса токенов:
 * категории (id, родитель, алиас, путь), пункты меню (алиас, ссылка) и материалы
 * (id, catid, алиас, заголовок, состояние). Из этого tools/build_catalog_index.py
 * собирает настоящие адреса страниц — по тому же правилу, что у Joomla:
 * пункт меню + относительный путь категорий.
 *
 * Запуск (обычно через сам индекс, он это делает сам):
 *   ./tools/server.sh put tools/dump_site_catalog.php /tmp/dump_site_catalog.php
 *   ./tools/server.sh ssh 'php /tmp/dump_site_catalog.php /home/c54016/fallout2d20.na4u.ru/www' \
 *       > datacache/site-catalog.json
 *
 * Только чтение: SELECT-ы, ничего не пишет.
 */
$root = rtrim($argv[1] ?? '', '/');
$cfg = @file_get_contents($root . '/configuration.php');
if ($cfg === false) {
    fwrite(STDERR, 'ERR нет configuration.php в ' . $root . PHP_EOL);
    exit(1);
}
$g = function ($n) use ($cfg) {
    return preg_match('/\$' . $n . "\s*=\s*'([^']*)'/", $cfg, $m) ? $m[1] : '';
};
$db = new mysqli($g('host'), $g('user'), $g('password'), $g('db'));
if ($db->connect_error) {
    fwrite(STDERR, 'ERR ' . $db->connect_error . PHP_EOL);
    exit(1);
}
$db->set_charset('utf8mb4');
$p = $g('dbprefix');
$out = array('site' => $g('live_site'), 'prefix' => $p,
             'categories' => array(), 'menu' => array(), 'articles' => array());

$sql = array(
    'categories' => "SELECT id, parent_id, title, alias, path, level, published, extension"
                  . " FROM {$p}categories",
    'menu' => "SELECT id, parent_id, title, alias, path, link, type, published, menutype"
            . " FROM {$p}menu",
    'articles' => "SELECT id, catid, title, alias, state, language, access"
                . " FROM {$p}content",
);
foreach ($sql as $key => $q) {
    $r = $db->query($q);
    if (!$r) {
        fwrite(STDERR, 'SQLERR ' . $db->error . PHP_EOL);
        exit(1);
    }
    while ($row = $r->fetch_assoc()) {
        $out[$key][] = $row;
    }
}
echo json_encode($out, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
