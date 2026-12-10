<?php
/**
 * menu_sync.php — собрать пункты меню по дереву категорий (идемпотентно).
 *
 * Зачем: категории заводятся пачками (сейчас оружие/броня/еда, дальше препараты,
 * напитки, хлам), и каждый раз вручную щёлкать «Меню → Добавить пункт → Блог
 * категории» — долго и легко забыть. Скрипт выравнивает меню по базе:
 *   • есть опубликованная категория — есть пункт меню (блог категории) с её
 *     названием, алиасом и вложенностью;
 *   • переименовали категорию/алиас — пункт обновится;
 *   • удалили/сняли категорию с публикации — пункт снимается с публикации
 *     (не удаляется: владелец может вернуть);
 *   • существующие пункты не дублируются и их ссылки не переписываются.
 *
 * Запуск на сервере:
 *     php /tmp/menu_sync.php /path/to/site            # применить
 *     php /tmp/menu_sync.php /path/to/site --dry      # только показать план
 *     php /tmp/menu_sync.php /path/to/site mainmenu secondmenu
 *
 * Какие меню обрабатываются: по умолчанию mainmenu (бургер) — там лежит полное
 * дерево. Вторым/третьим аргументом можно передать другие типы меню.
 *
 * Пункты категорий верхнего уровня, которые уже существуют (они открывают
 * «Список категорий», view=categories), сохраняют свою ссылку — обновляются
 * только название/алиас/вложенность/публикация. Новые пункты создаются как
 * «Блог категории» (view=category&layout=blog).
 *
 * После изменений пересобирается nested set и path — без этого SEF-роутер
 * отдаёт 404 (та же логика, что в tools/menu_rebuild.php).
 */

$siteRoot = rtrim($argv[1] ?? '', '/');
if (!$siteRoot || !is_file($siteRoot . '/configuration.php')) {
    fwrite(STDERR, "usage: php menu_sync.php <site_root> [menutype ...] [--dry]\n");
    exit(1);
}

$argvList = array_slice($argv, 2);
$dry      = in_array('--dry', $argvList, true);
$nest     = in_array('--nest', $argvList, true);     // переносить существующие пункты по дереву категорий
$rename   = in_array('--rename', $argvList, true);   // переименовывать существующие пункты по категориям
$menus    = array_values(array_filter($argvList, fn($a) => !str_starts_with($a, '--'))) ?: ['mainmenu'];

/** категории, для которых пункты не нужны */
const SKIP_CATS = [1, 2, 8, 22];   // корень, Uncategorised, api-test, Мусорка

$cfg = file_get_contents($siteRoot . '/configuration.php');
$get = function (string $name) use ($cfg): string {
    if (preg_match('/\$' . $name . "\s*=\s*'([^']*)'/", $cfg, $m)) { return $m[1]; }
    if (preg_match('/\$' . $name . '\s*=\s*"([^"]*)"/', $cfg, $m)) { return $m[1]; }
    return '';
};
$db = new mysqli($get('host'), $get('user'), $get('password'), $get('db'));
if ($db->connect_error) {
    fwrite(STDERR, 'БД: ' . $db->connect_error . "\n");
    exit(1);
}
$db->set_charset('utf8mb4');
$P = $get('dbprefix');

/* ---------- 1. категории (порядок — как в дереве) ------------------------- */

$categories = [];
$res = $db->query("SELECT id, parent_id, title, alias, published, level, lft FROM {$P}categories
                   WHERE extension = 'com_content' ORDER BY lft");
while ($r = $res->fetch_assoc()) {
    $categories[(int) $r['id']] = $r;
}
if (!$categories) {
    fwrite(STDERR, "категорий нет\n");
    exit(1);
}

/* ---------- 2. что уже есть в меню --------------------------------------- */

/** link-ключ категории, чтобы узнавать пункт по ссылке */
function catLinkKey(int $catId, string $link): bool
{
    return (bool) preg_match('/[?&]id=' . $catId . '(?:&|$)/', $link)
        && str_contains($link, 'option=com_content');
}

$report = ['created' => [], 'updated' => [], 'unpublished' => [], 'skipped' => [], 'hints' => []];

$componentId = (int) $db->query("SELECT extension_id FROM {$P}extensions
    WHERE type = 'component' AND element = 'com_content' LIMIT 1")->fetch_row()[0];

foreach ($menus as $menutype) {
    $items = [];
    $stmt = $db->prepare("SELECT id, title, alias, link, parent_id, published, params, browserNav
                          FROM {$P}menu WHERE menutype = ? ORDER BY lft");
    $stmt->bind_param('s', $menutype);
    $stmt->execute();
    $res = $stmt->get_result();
    while ($r = $res->fetch_assoc()) {
        $items[(int) $r['id']] = $r;
    }

    if (!$items) {
        echo "меню {$menutype}: пусто, пропускаю\n";
        continue;
    }

    /** пункт меню, привязанный к категории */
    $itemByCat = [];
    foreach ($items as $id => $item) {
        foreach (array_keys($categories) as $catId) {
            if (catLinkKey((int) $catId, (string) $item['link'])) {
                $itemByCat[(int) $catId] = (int) $id;
                break;
            }
        }
    }

    echo "меню {$menutype}: категорий " . count($categories) . ", пунктов уже привязано " . count($itemByCat) . "\n";

    /* обход дерева категорий сверху вниз: родительский пункт всегда известен раньше */
    $order = array_keys($categories);
    usort($order, fn($a, $b) => (int) $categories[$a]['lft'] <=> (int) $categories[$b]['lft']);

    // в Joomla 5 у меню нет ordering — порядок задаётся nested set (lft/rgt),
    // новый пункт вставляем в конец ветки

    foreach ($order as $catId) {
        $cat = $categories[$catId];
        if (in_array($catId, SKIP_CATS, true)) { continue; }

        $parentCat = (int) $cat['parent_id'];
        $parentMenuId = $parentCat > 1 ? ($itemByCat[$parentCat] ?? 1) : 1;

        // категория снята с публикации → пункт тоже
        if ((int) $cat['published'] !== 1) {
            if (isset($itemByCat[$catId]) && (int) $items[$itemByCat[$catId]]['published'] === 1) {
                $report['unpublished'][] = $cat['title'];
                if (!$dry) {
                    $db->query("UPDATE {$P}menu SET published = 0 WHERE id = " . (int) $itemByCat[$catId]);
                }
            }
            continue;
        }

        $title = (string) $cat['title'];
        $alias = (string) $cat['alias'];

        if (isset($itemByCat[$catId])) {
            $item = $items[$itemByCat[$catId]];
            $set  = [];

            // Название и вложенность существующих пунктов по умолчанию не трогаем:
            // оформление меню ручное, пункт может называться короче категории.
            // Нужно выровнять по базе — запускать с --rename / --nest.
            if ($item['title'] !== $title) {
                if ($rename) {
                    $set[] = "title = '" . $db->real_escape_string($title) . "'";
                } else {
                    $report['hints'][] = "{$item['title']} — категория называется «{$title}» (--rename)";
                }
            }
            if ($item['alias'] !== $alias && $rename) {
                $set[] = "alias = '" . $db->real_escape_string($alias) . "'";
            }
            if ((int) $item['parent_id'] !== $parentMenuId) {
                if ($nest) {
                    $set[] = 'parent_id = ' . (int) $parentMenuId;
                } else {
                    $report['hints'][] = "{$title} — в категориях лежит в другой ветке (--nest)";
                }
            }
            if ((int) $item['published'] !== 1) { $set[] = 'published = 1'; }
            if ($set) {
                $report['updated'][] = $title . ' (' . implode('; ', array_map(fn($s) => strtok($s, ' ='), $set)) . ')';
                if (!$dry) {
                    $db->query("UPDATE {$P}menu SET " . implode(', ', $set) . " WHERE id = " . (int) $item['id']);
                }
            }
            continue;
        }

        /* новый пункт: блог категории */
        $link   = 'index.php?option=com_content&view=category&layout=blog&id=' . $catId;
        $params = json_encode([
            'menu-anchor_title' => '', 'menu_anchor_css' => '', 'menu-anchor_rel' => '',
            'menu_image' => '', 'menu_text' => 1, 'menu_show' => 1,
            'show_page_heading' => 0, 'pageclass_sfx' => '',
        ], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);

        $report['created'][] = $title . ' → ' . $link;
        if ($dry) { continue; }

        $sql = "INSERT INTO {$P}menu
                (menutype, title, alias, note, path, link, type, published, parent_id, level,
                 component_id, checked_out, checked_out_time, browserNav, access, img,
                 template_style_id, params, lft, rgt, home, language, client_id, publish_up, publish_down)
                VALUES (?, ?, ?, '', '', ?, 'component', 1, ?, 1, ?, NULL, NULL, 0, 1, '',
                        0, ?, 0, 0, 0, '*', 0, NULL, NULL)";
        $stmt = $db->prepare($sql);
        $stmt->bind_param('ssssiis', $menutype, $title, $alias, $link, $parentMenuId, $componentId, $params);
        if (!$stmt->execute()) {
            fwrite(STDERR, "ошибка вставки {$title}: {$db->error}\n");
            continue;
        }
        $itemByCat[$catId] = (int) $db->insert_id;
    }
}

/* ---------- 3. отчёт ------------------------------------------------------ */

$fmt = function (array $list): string {
    return $list ? '  - ' . implode("\n  - ", array_slice($list, 0, 40)) . (count($list) > 40 ? "\n  … ещё " . (count($list) - 40) : '') : '  (нет)';
};
echo "\nсоздано: " . count($report['created']) . "\n" . $fmt($report['created']) . "\n";
echo "обновлено: " . count($report['updated']) . "\n" . $fmt($report['updated']) . "\n";
echo "снято с публикации: " . count($report['unpublished']) . "\n" . $fmt($report['unpublished']) . "\n";
if ($report['hints']) {
    echo "расхождения с базой (не менял, нужен флаг): " . count($report['hints']) . "\n" . $fmt($report['hints']) . "\n";
}

if ($dry) {
    echo "\n--dry: база не менялась\n";
    exit(0);
}

/* ---------- 4. пересборка nested set + path ------------------------------ */

$res  = $db->query("SELECT id, parent_id, alias, lft FROM {$P}menu ORDER BY lft, id");
$rows = [];
while ($r = $res->fetch_assoc()) { $rows[(int) $r['id']] = $r; }

$children = [];
foreach ($rows as $id => $r) {
    if ($id === 1) { continue; }
    $parent = (int) $r['parent_id'];
    if ($parent === $id || !isset($rows[$parent])) { $parent = 1; }
    $children[$parent][] = $id;
}
foreach ($children as &$ch) {
    usort($ch, fn($a, $b) => ((int) $rows[$a]['lft'] <=> (int) $rows[$b]['lft']) ?: ($a <=> $b));
}
unset($ch);

$counter = 0;
$seen    = [];
$assign  = function (int $id, int $level, string $parentPath) use (&$assign, &$counter, $children, $rows, &$seen, $db, $P) {
    if (isset($seen[$id])) { return; }
    $seen[$id] = true;
    $path = $id === 1 ? '' : ($parentPath === '' ? $rows[$id]['alias'] : $parentPath . '/' . $rows[$id]['alias']);
    $lft  = ++$counter;
    foreach ($children[$id] ?? [] as $childId) { $assign($childId, $level + 1, $path); }
    $rgt = ++$counter;
    $db->query("UPDATE {$P}menu SET lft = {$lft}, rgt = {$rgt}, level = {$level},
                path = '" . $db->real_escape_string($path) . "' WHERE id = {$id}");
};
$assign(1, 0, '');

echo "nested set пересобран, path обновлён\n";
echo "не забудьте очистить кэш: rm -rf cache/*\n";
