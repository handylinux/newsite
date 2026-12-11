<?php
// _rename_kraft.php — переименование статей каталога под книжные термины.
//   php _rename_kraft.php <site_root> <pairs.json> <backup.json> [--apply]
// pairs.json: [{"id":591,"old":"Стимпак (разбавленный)","new":"Разбавленный Стимпак"}, ...]
// Меняет title статьи и все вхождения старого названия в introtext/fulltext
// (в теле статьи название стоит в <h2 class="page-title"> и в alt картинки).
// Алиас не трогаем: адреса страниц остаются прежними.

$root = $argv[1] ?? '';
$pairsFile = $argv[2] ?? '';
$backupFile = $argv[3] ?? '';
$apply = in_array('--apply', $argv, true);
if (!$root || !$pairsFile) { fwrite(STDERR, "usage: php _rename_kraft.php <root> <pairs.json> <backup.json> [--apply]\n"); exit(1); }

require $root . '/configuration.php';
$cfg = new JConfig();
$db = new mysqli($cfg->host, $cfg->user, $cfg->password, $cfg->db, (int)($cfg->dbport ?: 3306));
if ($db->connect_error) { fwrite(STDERR, 'db: ' . $db->connect_error . "\n"); exit(1); }
$db->set_charset('utf8mb4');

$pairs = json_decode(file_get_contents($pairsFile), true);
$backup = [];
$rows = 0;
foreach ($pairs as $p) {
    $id = (int)$p['id'];
    $old = $p['old'];
    $new = $p['new'];
    $st = $db->prepare('SELECT id, title, introtext, `fulltext` FROM jos_content WHERE id = ?');
    $st->bind_param('i', $id);
    $st->execute();
    $row = $st->get_result()->fetch_assoc();
    $st->close();
    if (!$row) { echo "  пропуск: статьи $id нет\n"; continue; }
    $backup[] = $row;
    $intro = $row['introtext'];
    $full = $row['fulltext'];
    $n1 = substr_count($intro, $old);
    $n2 = substr_count($full, $old);
    $titleChange = ($row['title'] !== $new);
    printf("  %-4d %-34s → %-34s (в тексте %d, title %s)%s\n",
        $id, $row['title'], $new, $n1 + $n2, $titleChange ? 'меняем' : 'уже', $apply ? '' : '  [dry]');
    if (!$apply) { continue; }
    $newIntro = str_replace($old, $new, $intro);
    $newFull = str_replace($old, $new, $full);
    $up = $db->prepare('UPDATE jos_content SET title = ?, introtext = ?, `fulltext` = ? WHERE id = ?');
    $up->bind_param('sssi', $new, $newIntro, $newFull, $id);
    if (!$up->execute()) { fwrite(STDERR, "  ошибка $id: " . $up->error . "\n"); }
    else { $rows++; }
    $up->close();
}
if ($backupFile) {
    file_put_contents($backupFile, json_encode($backup, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT));
    echo 'бэкап: ' . $backupFile . "\n";
}
echo $apply ? "обновлено статей: $rows\n" : "режим проверки, ничего не записано\n";
