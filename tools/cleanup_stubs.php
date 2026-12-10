<?php
/**
 * cleanup_stubs.php — убрать в корзину статьи-пустышки и почистить мусорный fulltext.
 *
 * Зачем: в Joomla страница показывает introtext + fulltext. После миграции у части
 * материалов остался старый текст в fulltext — он вылезает простынёй под разметкой
 * (так было у «Экскаваторной»: 11 КБ старого текста). И отдельно — статьи без
 * единого символа в introtext: пустые страницы в категориях.
 *
 * Запуск: php /tmp/cleanup_stubs.php <site_root> [--dry]
 */
$root = $argv[1] ?? '/home/c54016/fallout2d20.na4u.ru/www';
$dry  = in_array('--dry', $argv, true);

// пустые статьи: служебные заготовки и дубли заполненных версий
$stubs = [232, 234, 240, 247, 249, 250, 251, 261, 265, 379, 473, 474];
// материалы, у которых старый fulltext дублирует новую разметку
$clearFull = [475];

require $root . '/configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
if ($m->connect_error) { fwrite(STDERR, $m->connect_error . "\n"); exit(1); }
$m->set_charset('utf8mb4');

$ids = implode(',', $stubs);
$backup = ['stubs' => [], 'fulltext_cleared' => []];
$res = $m->query("SELECT id, catid, title, alias, state, CHAR_LENGTH(introtext) i_len, "
    . "CHAR_LENGTH(`fulltext`) f_len FROM jos_content WHERE id IN ($ids)");
while ($r = $res->fetch_assoc()) {
    $backup['stubs'][] = $r;
    if ((int) $r['i_len'] > 0) {
        fwrite(STDERR, "СТОП: статья {$r['id']} «{$r['title']}» не пустая — уборка отменена\n");
        exit(2);
    }
}
foreach ($clearFull as $id) {
    $r = $m->query("SELECT CHAR_LENGTH(`fulltext`) fl FROM jos_content WHERE id=$id")->fetch_assoc();
    $backup['fulltext_cleared'][] = ['id' => $id, 'len' => (int) $r['fl']];
}

$file = '/tmp/cleanup-stubs-' . date('Ymd-His') . '.json';
file_put_contents($file, json_encode($backup, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT));
echo "бэкап: $file\n";

if ($dry) {
    foreach ($backup['stubs'] as $s) { echo "  в корзину: [{$s['catid']}] {$s['title']} (id {$s['id']})\n"; }
    foreach ($backup['fulltext_cleared'] as $f) { echo "  очистить fulltext: id {$f['id']} ({$f['len']} симв.)\n"; }
    exit(0);
}

$m->query("UPDATE jos_content SET state=-2 WHERE id IN ($ids) AND state=1");
echo "в корзину статей: " . $m->affected_rows . "\n";

$m->query("UPDATE jos_content SET `fulltext`='' WHERE id IN (" . implode(',', $clearFull) . ")");
echo "fulltext очищен: " . $m->affected_rows . "\n";
