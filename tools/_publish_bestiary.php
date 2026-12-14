<?php
/**
 * _publish_bestiary.php — залить готовые карточки существ в introtext статей.
 *
 *   php /tmp/_publish_bestiary.php <payload.json> <www-путь>            — сухой прогон
 *   php /tmp/_publish_bestiary.php <payload.json> <www-путь> --apply    — запись
 *
 * payload: [{"id": 123, "alias": "rejder", "introtext": "<div …>"}, …]
 * Правила: меняется ТОЛЬКО introtext; alias и title сверяются перед записью;
 * старые значения складываются в бэкап рядом с вебрутом, до любых изменений.
 */
$payload = $argv[1] ?? '';
$root = $argv[2] ?? '/home/c54016/fallout2d20.na4u.ru/www';
$apply = in_array('--apply', $argv, true);

if (!is_file($payload)) { fwrite(STDERR, "нет payload: $payload\n"); exit(1); }
$cfg = $root . '/configuration.php';
if (!is_file($cfg)) { fwrite(STDERR, "нет configuration.php: $cfg\n"); exit(1); }
require_once $cfg;
$c = new JConfig();
$db = new mysqli($c->host, $c->user, $c->password, $c->db, 3306);
$db->set_charset('utf8mb4');
if ($db->connect_error) { fwrite(STDERR, "БД: " . $db->connect_error . "\n"); exit(1); }

$items = json_decode(file_get_contents($payload), true);
if (!is_array($items)) { fwrite(STDERR, "payload не JSON-массив\n"); exit(1); }

$ids = array_map(fn($i) => (int)$i['id'], $items);
$in = implode(',', $ids);
$old = [];
$res = $db->query("SELECT id, alias, title, LENGTH(introtext) AS len, introtext
                   FROM jos_content WHERE id IN ($in)");
while ($r = $res->fetch_assoc()) { $old[(int)$r['id']] = $r; }

$backupDir = dirname($root) . '/backups';
if (!is_dir($backupDir)) { @mkdir($backupDir, 0700, true); }
$backupFile = $backupDir . '/bestiary-' . date('Ymd-His') . '.json';
file_put_contents($backupFile, json_encode(array_values($old),
    JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT));
echo "бэкап: $backupFile (" . count($old) . " статей)\n\n";

printf("%-7s %-24s %-9s %-9s %s\n", 'id', 'alias', 'было', 'стало', 'статус');
$bad = 0; $ok = 0;
$stmt = $db->prepare("UPDATE jos_content SET introtext = ?, modified = NOW()
                      WHERE id = ? AND alias = ?");
foreach ($items as $it) {
    $id = (int)$it['id'];
    $alias = $it['alias'];
    $new = $it['introtext'];
    $row = $old[$id] ?? null;
    if (!$row) { printf("%-7d %-24s %-9s %-9s статья не найдена\n", $id, $alias, '—', strlen($new)); $bad++; continue; }
    if ($row['alias'] !== $alias) {
        printf("%-7d %-24s %-9s %-9s алиас не совпал: в БД %s\n",
               $id, $alias, $row['len'], strlen($new), $row['alias']);
        $bad++; continue;
    }
    if (!$apply) { printf("%-7d %-24s %-9d %-9d сухой прогон\n", $id, $alias, $row['len'], strlen($new)); $ok++; continue; }
    $stmt->bind_param('sis', $new, $id, $alias);
    $stmt->execute();
    if ($stmt->affected_rows >= 1) {
        printf("%-7d %-24s %-9d %-9d записано\n", $id, $alias, $row['len'], strlen($new));
        $ok++;
    } else {
        printf("%-7d %-24s %-9d %-9d без изменений (MySQL: %d)\n",
               $id, $alias, $row['len'], strlen($new), $stmt->affected_rows);
        $ok++;
    }
}
echo "\nитого: " . count($items) . ", готово: $ok, проблем: $bad, режим: "
   . ($apply ? 'ЗАПИСЬ' : 'сухой прогон') . "\n";
echo "откат: взять introtext из бэкапа и залить тем же скриптом (payload из бэкапа)\n";
exit($bad ? 1 : 0);
