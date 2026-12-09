<?php
/**
 * menu_set.php — переписать ссылку пункта меню (для правки после уборки категорий).
 * Запуск на сервере: php /tmp/menu_set.php <menu_id> <link> <site_root>
 * Пример: php /tmp/menu_set.php 118 'index.php?option=com_content&view=category&layout=blog&id=39' /home/c54016/fallout2d20.na4u.ru/www
 */
$id   = (int) ($argv[1] ?? 0);
$link = $argv[2] ?? '';
$root = $argv[3] ?? '/home/c54016/fallout2d20.na4u.ru/www';
if (!$id || $link === '') { fwrite(STDERR, "нужны id и ссылка\n"); exit(1); }

require $root . '/configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
if ($m->connect_error) { fwrite(STDERR, $m->connect_error . "\n"); exit(1); }
$m->set_charset('utf8mb4');

$row = $m->query("SELECT title, link FROM jos_menu WHERE id=$id")->fetch_assoc();
if (!$row) { fwrite(STDERR, "пункт меню $id не найден\n"); exit(1); }
$stmt = $m->prepare("UPDATE jos_menu SET link=? WHERE id=?");
$stmt->bind_param('si', $link, $id);
$stmt->execute();
echo "меню {$id} «{$row['title']}»: {$row['link']} → $link\n";
