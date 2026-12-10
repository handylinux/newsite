<?php
/**
 * set_home_menu.php — перевести пункт меню id=101 (главная сайта) на материал.
 * Запуск на сервере:  php /tmp/set_home_menu.php <article_id> <site_root>
 * Правки: link → view=article&id=<id>, params → гасим заголовок/дату/автора,
 * pageclass_sfx = home-page (по нему можно цеплять точечные правила).
 */
$artId = (int) ($argv[1] ?? 0);
$root  = $argv[2] ?? '/home/c54016/fallout2d20.na4u.ru/www';
if (!$artId) { fwrite(STDERR, "нужен id материала\n"); exit(1); }

require $root . '/configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
if ($m->connect_error) { fwrite(STDERR, $m->connect_error . "\n"); exit(1); }
$m->set_charset('utf8mb4');

$row = $m->query("SELECT id, link, params FROM jos_menu WHERE id=101")->fetch_assoc();
if (!$row) { fwrite(STDERR, "пункт меню 101 не найден\n"); exit(1); }
echo "было: {$row['link']}\n";

$p = json_decode($row['params'], true);
if (!is_array($p)) { $p = []; }
$set = [
    'show_title' => '0', 'link_titles' => '0', 'show_page_heading' => '0',
    'show_intro' => '1', 'show_category' => '0', 'link_category' => '0',
    'show_parent_category' => '0', 'show_associations' => '0',
    'show_author' => '0', 'show_create_date' => '0', 'show_modify_date' => '0',
    'show_publish_date' => '0', 'show_item_navigation' => '0', 'show_vote' => '0',
    'show_hits' => '0', 'show_tags' => '0', 'show_print_icon' => '0',
    'show_email_icon' => '0', 'show_pagination' => '0', 'show_pagination_results' => '0',
    'show_feed_link' => '0', 'menu_text' => 1, 'menu_show' => 1,
    'pageclass_sfx' => 'home-page',
];
$p = array_merge($p, $set);
$params = json_encode($p, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
$link = 'index.php?option=com_content&view=article&id=' . $artId;

$stmt = $m->prepare("UPDATE jos_menu SET link=?, params=?, published=1 WHERE id=101");
$stmt->bind_param('ss', $link, $params);
$stmt->execute();
echo "стало: $link\n";
echo 'params: ' . substr($params, 0, 120) . "…\n";
