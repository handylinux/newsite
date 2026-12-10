<?php
/**
 * cleanup_empty_cats.php — убрать в корзину пустые/дублирующие категории.
 *
 * Правило: категория-дубль или категория без единого материала с текстом
 * отправляется в корзину (published = -2), а её статьи-пустышки — тоже в корзину
 * (state = -2). Перед этим всё сохраняется в /tmp/cleanup-backup-<ts>.json.
 *
 * Запуск: php /tmp/cleanup_empty_cats.php <site_root> [--dry]
 */
$root = $argv[1] ?? '/home/c54016/fallout2d20.na4u.ru/www';
$dry  = in_array('--dry', $argv, true);

// дубли и мусор: 13/14 — пустые копии настоящих 39/41; 42–48 — пустой второй
// комплект подкатегорий под «Снаряжение»; 26/40 «Перки!»; 34 «Лёгкое оружие»; 8 api-test
$cats = [8, 13, 14, 26, 34, 40, 42, 43, 44, 45, 47, 48];

require $root . '/configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
if ($m->connect_error) { fwrite(STDERR, $m->connect_error . "\n"); exit(1); }
$m->set_charset('utf8mb4');

$ids = implode(',', $cats);
$backup = ['categories' => [], 'articles' => []];

$res = $m->query("SELECT id, title, alias, parent_id, published FROM jos_categories WHERE id IN ($ids)");
while ($r = $res->fetch_assoc()) { $backup['categories'][] = $r; }

$res = $m->query("SELECT id, title, alias, catid, state, LENGTH(introtext) len FROM jos_content WHERE catid IN ($ids)");
while ($r = $res->fetch_assoc()) { $backup['articles'][] = $r; }

$file = '/tmp/cleanup-backup-' . date('Ymd-His') . '.json';
file_put_contents($file, json_encode($backup, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT));
echo "бэкап: $file (" . count($backup['categories']) . " категорий, "
   . count($backup['articles']) . " статей)\n";

foreach ($backup['articles'] as $a) {
    if ((int) $a['len'] > 0) {
        echo "  ! в категории {$a['catid']} есть материал с текстом: {$a['title']} (id {$a['id']}) — не трогаю\n";
    }
}

$filled = 0;
foreach ($backup['articles'] as $a) { if ((int) $a['len'] > 0) { $filled++; } }
if ($filled > 0) { fwrite(STDERR, "СТОП: в выбранных категориях есть тексты — уборка отменена\n"); exit(2); }

if ($dry) {
    echo "— сухой прогон, ничего не меняю\n";
    foreach ($backup['categories'] as $c) { echo "  категория {$c['id']} {$c['title']}\n"; }
    exit(0);
}

$m->query("UPDATE jos_content SET state=-2 WHERE catid IN ($ids) AND state=1");
$m->query("UPDATE jos_categories SET published=-2 WHERE id IN ($ids)");
echo "в корзину: " . $m->affected_rows . " — проверьте ниже\n";

$res = $m->query("SELECT id, title, published FROM jos_categories WHERE id IN ($ids) ORDER BY id");
while ($r = $res->fetch_assoc()) {
    echo "  {$r['id']} {$r['title']} → published={$r['published']}\n";
}
