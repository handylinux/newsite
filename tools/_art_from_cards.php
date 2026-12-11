<?php
// _art_from_cards.php [site_root] [--dry]
// В статьях расходников заменить заглушку «арт» на готовое превью витрины
// images/cards/<алиас>.webp — тот же арт, что видит карточка в витрине.
$dry = in_array('--dry', $argv, true);
$rootArg = '/home/c54016/fallout2d20.na4u.ru/www';
foreach (array_slice($argv, 1) as $a) { if ($a !== '--dry' && is_dir($a)) { $rootArg = $a; } }
chdir($rootArg);
require 'configuration.php';
$C = new JConfig();
$m = new mysqli($C->host, $C->user, $C->password, $C->db);
if ($m->connect_error) { fwrite(STDERR, 'БД: ' . $m->connect_error . PHP_EOL); exit(1); }
$m->set_charset('utf8mb4');
$p = $C->dbprefix;
$root = getcwd();

$upd = $m->prepare("UPDATE {$p}content SET introtext = ?, modified = NOW() WHERE id = ?");
$r = $m->query("SELECT id, alias, title, introtext FROM {$p}content
                WHERE introtext LIKE '%consumable-desc__art is-placeholder%'");
$done = 0; $miss = [];
while ($row = $r->fetch_assoc()) {
    $file = 'images/cards/' . $row['alias'] . '.webp';
    if (!is_file($root . '/' . $file)) { $miss[] = $row['alias']; continue; }
    $img = '<div class="consumable-desc__art"><img src="/' . $file . '" alt="'
         . htmlspecialchars($row['title'], ENT_QUOTES) . '" loading="lazy" decoding="async"></div>';
    $new = preg_replace('#<div class="consumable-desc__art is-placeholder"><span>арт</span></div>#',
                        str_replace('$', '\\$', $img), $row['introtext'], 1, $cnt);
    if (!$cnt) continue;
    echo ($dry ? '(dry) ' : '') . $row['id'] . ' ' . $row['title'] . ' → ' . $file . PHP_EOL;
    if (!$dry) { $upd->bind_param('si', $new, $row['id']); $upd->execute(); }
    $done++;
}
echo 'заменено: ' . $done . PHP_EOL;
if ($miss) echo 'нет превью: ' . implode(', ', $miss) . PHP_EOL;
if (!$dry) { shell_exec('rm -rf ' . $root . '/cache/com_content/*'); echo "кэш сброшен" . PHP_EOL; }
