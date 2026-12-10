<?php
/**
 * hidden_menu_articles.php — скрытое меню со статьями правил.
 *
 * Зачем: у статьи без своего пункта меню Joomla не строит SEF-адрес и подставляет
 * Itemid главной (из-за этого на страницах правил вылезала шапка-баннер, привязанная
 * только к главной). Скрытый пункт меню (Display in Menu = No) даёт статье
 * собственный Itemid и чистый адрес /<alias>.
 *
 * Идемпотентно: повторный запуск обновляет существующие пункты.
 * Запуск: php /tmp/hidden_menu_articles.php /path/to/site
 */

$root = rtrim($argv[1] ?? '', '/');
if (!$root || !is_file($root . '/configuration.php')) {
    fwrite(STDERR, "usage: php hidden_menu_articles.php <site_root>\n");
    exit(1);
}
$cfg = file_get_contents($root . '/configuration.php');
$get = function (string $n) use ($cfg): string {
    if (preg_match('/\$' . $n . "\s*=\s*'([^']*)'/", $cfg, $m)) { return $m[1]; }
    if (preg_match('/\$' . $n . '\s*=\s*"([^"]*)"/', $cfg, $m)) { return $m[1]; }
    return '';
};
$db = new mysqli($get('host'), $get('user'), $get('password'), $get('db'));
$db->set_charset('utf8mb4');
$P = $get('dbprefix');

/* ---------- статьи, которым нужен свой адрес ------------------------------ */

$wanted = [
    // alias => id статьи
    'pravila-igry'          => 205,   // хаб «Правила игры» (был SPPB 208)
    'chto-nuzhno-dlya-igry' => 203,
    'atributy-special'      => 204,
    'kak-ispolzovat-udachu' => 212,
    'proizvodnye'           => 563,
    'navyki'                => 560,
    'testy-navykov'         => 561,
    'ochki-dejstvij'        => 562,
];

/* ---------- тип меню ------------------------------------------------------ */

$menutype = 'hidden';
$db->query("INSERT INTO {$P}menu_types (menutype, title, description, client_id)
            SELECT '{$menutype}', 'Скрытое (адреса статей)', 'Пункты не показываются в меню — нужны только для SEF-адресов', 0
            WHERE NOT EXISTS (SELECT 1 FROM {$P}menu_types WHERE menutype = '{$menutype}' AND client_id = 0)");

$componentId = (int) $db->query("SELECT extension_id FROM {$P}extensions
    WHERE type='component' AND element='com_content' LIMIT 1")->fetch_row()[0];

/**
 * Создать/обновить скрытый пункт меню.
 */
function hidden_menu_item(mysqli $db, string $P, string $menutype, int $componentId,
                          string $alias, string $link, string $title, array $extra = []): void
{
    $title  = $db->real_escape_string($title);
    $params = $db->real_escape_string(json_encode(array_merge([
        'menu-anchor_title' => '', 'menu_anchor_css' => '', 'menu-anchor_rel' => '',
        'menu_image' => '', 'menu_text' => 1, 'menu_show' => 1,
    ], $extra)));

    $exists = $db->query("SELECT id FROM {$P}menu WHERE menutype='{$menutype}' AND link='{$link}' LIMIT 1");
    if ($exists && $exists->num_rows) {
        $id = (int) $exists->fetch_row()[0];
        $db->query("UPDATE {$P}menu SET title='{$title}', alias='{$alias}', published=1, params='{$params}' WHERE id={$id}");
        echo "обновлён пункт {$id}: /{$alias}\n";
        return;
    }
    $db->query("INSERT INTO {$P}menu
        (menutype, title, alias, note, path, link, type, published, parent_id, level, component_id,
         checked_out, checked_out_time, browserNav, access, img, template_style_id, params,
         lft, rgt, home, language, client_id, publish_up, publish_down)
        VALUES ('{$menutype}', '{$title}', '{$alias}', '', '', '{$link}', 'component', 1, 1, 1, {$componentId},
                NULL, NULL, 0, 1, '', 0, '{$params}', 0, 0, 0, '*', 0, NULL, NULL)");
    echo "создан пункт {$db->insert_id}: /{$alias}\n";
}

// Page Class Suffix «content-lines» включает черты под h3 в тексте этой страницы
// (см. assets/art-line.css). Убрать суффикс в админке — черты исчезнут.
$pageSuffix = ['pageclass_sfx' => 'content-lines'];

foreach ($wanted as $alias => $articleId) {
    $res = $db->query("SELECT title FROM {$P}content WHERE id = {$articleId}");
    if (!$res || !$res->num_rows) { echo "статья {$articleId} не найдена, пропуск\n"; continue; }
    hidden_menu_item($db, $P, $menutype, $componentId, $alias,
        'index.php?option=com_content&view=article&id=' . $articleId, $res->fetch_row()[0], $pageSuffix);
}

/* ---------- категории, которым нужен свой адрес --------------------------- */
/* Без пункта меню категория не открывается по SEF (404), а на неё ведёт
   кнопка «Назад в категорию» со статей правил. */

$wantedCats = [
    'razdel-pravila-igry' => 49,   // «Правила игры» — раздел статей 203/204/205/212/560–563
];

foreach ($wantedCats as $alias => $catId) {
    $res = $db->query("SELECT title FROM {$P}categories WHERE id = {$catId} AND published = 1");
    if (!$res || !$res->num_rows) { echo "категория {$catId} не найдена, пропуск\n"; continue; }
    // Заголовок страницы выводим, служебные колонки (автор, просмотры, фильтр) — нет.
    hidden_menu_item($db, $P, $menutype, $componentId, $alias,
        'index.php?option=com_content&view=category&id=' . $catId, $res->fetch_row()[0], [
            'show_page_heading' => 1,
            'page_heading'      => 'Правила игры',
            'list_show_author'  => 0,
            'list_show_hits'    => 0,
            'list_show_date'    => 0,
            'show_headings'     => 0,
            'show_no_articles'  => 0,
            'filter_field'      => 'hide',
            'show_pagination_limit' => 0,
        ] + $pageSuffix);
}

echo "готово. Дальше: php menu_rebuild.php <site_root> и чистка cache/\n";
