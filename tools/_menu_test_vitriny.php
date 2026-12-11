<?php
/**
 * _menu_test_vitriny.php [site_root] [--dry]
 * Две тестовые страницы в отдельном меню «Тест» (menutype=test, модуля нет —
 * меню нигде не выводится, страницы доступны по прямым ссылкам).
 *   vitrina-3-kompakt — витрина категории 51, 3 столбца, компактные карточки
 *   vitrina-4         — витрина категории 51, 4 столбца, обычные карточки
 * Идемпотентно: повторный запуск ничего не дублирует, только сообщает id.
 */
$root = rtrim($argv[1] ?? '/home/c54016/fallout2d20.na4u.ru/www', '/');
$dry  = in_array('--dry', $argv, true);
chdir($root);
require 'configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
if ($m->connect_error) { fwrite(STDERR, 'БД: ' . $m->connect_error . "\n"); exit(1); }
$m->set_charset('utf8mb4');
$p = $c->dbprefix;

$menuType = 'test';

// 1. тип меню
$r = $m->query("SELECT id FROM {$p}menu_types WHERE menutype='$menuType'");
if ($r->num_rows === 0) {
    echo $dry ? "(dry) создать тип меню test\n" : '';
    if (!$dry) {
        $ord = (int) ($m->query("SELECT COALESCE(MAX(ordering),0)+1 FROM {$p}menu_types")->fetch_row()[0] ?? 1);
        $m->query("INSERT INTO {$p}menu_types (asset_id, menutype, title, description, client_id, ordering)
                   VALUES (0, '$menuType', 'Тест', 'Временные тестовые страницы витрин', 0, $ord)");
        echo "тип меню test создан\n";
    }
} else {
    echo "тип меню test уже есть\n";
}

// 2. компонент com_content
$comp = (int) ($m->query("SELECT extension_id FROM {$p}extensions
    WHERE type='component' AND element='com_content' LIMIT 1")->fetch_row()[0] ?? 0);

// 3. пункты
$items = [
    [
        'title'  => 'Тест: витрина 3 столбца, компакт',
        'alias'  => 'vitrina-3-kompakt',
        'params' => [
            'pageclass_sfx'      => 'vitrina vitrina-3 vitrina-compact',
            'num_lead'           => '0',
            'num_intro_articles' => '0',
            'num_links'          => '0',
            'show_pagination'    => '0',
            'show_page_heading'  => '0',
            'show_category_title' => '1',
        ],
    ],
    [
        'title'  => 'Тест: витрина 3 столбца, карточка 274',
        'alias'  => 'vitrina-3-274',
        'params' => [
            'pageclass_sfx'      => 'vitrina vitrina-3 vitrina-w274',
            'num_lead'           => '0',
            'num_intro_articles' => '0',
            'num_links'          => '0',
            'show_pagination'    => '0',
            'show_page_heading'  => '0',
            'show_category_title' => '1',
        ],
    ],
    [
        'title'  => 'Тест: витрина 3 столбца, карточка 274, зазор 20',
        'alias'  => 'vitrina-3-274-g20',
        'params' => [
            'pageclass_sfx'      => 'vitrina vitrina-3 vitrina-w274 vitrina-g20',
            'num_lead'           => '0',
            'num_intro_articles' => '0',
            'num_links'          => '0',
            'show_pagination'    => '0',
            'show_page_heading'  => '0',
            'show_category_title' => '1',
        ],
    ],
    [
        'title'  => 'Тест: витрина 4 столбца',
        'alias'  => 'vitrina-4',
        'params' => [
            'pageclass_sfx'      => 'vitrina vitrina-4',
            'num_lead'           => '0',
            'num_intro_articles' => '0',
            'num_links'          => '0',
            'show_pagination'    => '0',
            'show_page_heading'  => '0',
            'show_category_title' => '1',
        ],
    ],
];

foreach ($items as $it) {
    $alias = $m->real_escape_string($it['alias']);
    $r = $m->query("SELECT id, path FROM {$p}menu WHERE menutype='$menuType' AND alias='$alias' LIMIT 1");
    if ($r->num_rows) {
        $row = $r->fetch_row();
        echo "пункт {$it['alias']} уже есть: id {$row[0]}, path {$row[1]}\n";
        continue;
    }
    $title  = $m->real_escape_string($it['title']);
    $params = $m->real_escape_string(json_encode($it['params'], JSON_UNESCAPED_UNICODE));
    $link   = 'index.php?option=com_content&view=category&layout=blog&id=51';
    $maxRgt = (int) ($m->query("SELECT COALESCE(MAX(rgt),1) FROM {$p}menu")->fetch_row()[0]);
    $lft = $maxRgt + 1;
    $rgt = $lft + 1;
    echo ($dry ? '(dry) ' : '') . "добавляю {$it['alias']}: lft $lft, rgt $rgt\n";
    if ($dry) { continue; }
    $m->query("INSERT INTO {$p}menu
        (menutype, title, alias, note, path, link, type, published, parent_id, level, component_id,
         browserNav, access, img, template_style_id, params, lft, rgt, home, language, client_id,
         publish_up, publish_down)
        VALUES ('$menuType', '$title', '$alias', '', '$alias', '$link', 'component', 1, 1, 1, $comp,
         0, 1, '', 0, '$params', $lft, $rgt, 0, '*', 0, NULL, NULL)");
    if ($m->error) { fwrite(STDERR, "SQL: {$m->error}\n"); exit(1); }
    echo "  id {$m->insert_id}\n";
}

// 4. кэш
if (!$dry) {
    foreach (glob($root . '/cache/*', GLOB_ONLYDIR) ?: [] as $d) {
        array_map('unlink', glob($d . '/*') ?: []);
    }
    echo "кэш очищен\n";
}
echo "ссылки: /vitrina-3-kompakt , /vitrina-3-274 , /vitrina-4\n";
