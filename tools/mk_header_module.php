<?php
/**
 * mk_header_module.php — создать/обновить модуль «Header» (баннер-шапка) и место
 * под него в раскладке Helix (позиция title).
 *
 * Запуск на сервере: php /tmp/mk_header_module.php
 * Идемпотентно: повторный запуск обновляет контент/привязку, второй ряд в
 * раскладку не добавляет и второй модуль не создаёт.
 */

chdir('/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
if ($m->connect_error) {
    fwrite(STDERR, 'DB: ' . $m->connect_error . PHP_EOL);
    exit(1);
}
$m->set_charset('utf8mb4');
$P = $c->dbprefix;

/* ---------- 1. место в раскладке шаблона (позиция title) ------------------ */

$res = $m->query("SELECT id, params FROM {$P}template_styles WHERE client_id = 0 AND home = 1 LIMIT 1");
$style = $res->fetch_assoc();
$params = json_decode($style['params'], true);
$layout = json_decode($params['layout'], true);

$hasTitle = false;
foreach ($layout as $row) {
    foreach ($row['attr'] ?? [] as $col) {
        if (($col['settings']['name'] ?? '') === 'title') {
            $hasTitle = true;
        }
    }
}

if (!$hasTitle) {
    $colSettings = [
        'grid_size' => 12, 'column_type' => 0, 'name' => 'title', 'sticky_position' => 0,
        'custom_class' => 'site-hero-col',
        'xxl_col' => '', 'xl_col' => '', 'lg_col' => '', 'md_col' => '', 'sm_col' => '', 'xs_col' => '',
        'hide_on_phone' => 0, 'hide_on_large_phone' => 0, 'hide_on_tablet' => 0,
        'hide_on_small_desktop' => 0, 'hide_on_desktop' => 0, 'hide_on_ex_large_desktop' => 0,
    ];
    $row = [
        'type' => 'row',
        'layout' => 12,
        'settings' => [
            'name' => 'Header', 'fluidrow' => 1, 'custom_class' => 'site-hero-row',
            'padding' => '', 'margin' => '', 'color' => '', 'link_color' => '', 'link_hover_color' => '',
            'background_color' => '', 'background_image' => '', 'background_repeat' => '',
            'background_size' => '', 'background_attachment' => '', 'background_position' => '',
            'hide_on_phone' => 0, 'hide_on_large_phone' => 0, 'hide_on_tablet' => 0,
            'hide_on_small_desktop' => 0, 'hide_on_desktop' => 0, 'hide_on_ex_large_desktop' => 0,
        ],
        'attr' => [['type' => 'sp_col', 'settings' => $colSettings]],
    ];
    // после строки с верхним меню (topmenu), перед контентом
    array_splice($layout, 2, 0, [$row]);
    $params['layout'] = json_encode($layout, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    $newParams = $m->real_escape_string(json_encode($params, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES));
    $m->query("UPDATE {$P}template_styles SET params = '{$newParams}' WHERE id = " . (int) $style['id']);
    echo "раскладка: ряд с позицией title добавлен\n";
} else {
    echo "раскладка: позиция title уже есть, не трогаю\n";
}

/* ---------- 2. модуль «Header» -------------------------------------------- */

$content = <<<'HTML'
<div class="site-hero">
    <img class="site-hero__logo" src="/images/hero/site-logo.webp" alt="Fallout 2d20" width="1200" height="516" loading="eager" decoding="async">
</div>
HTML;

$modParams = json_encode([
    'prepare_content' => 0,
    'backgroundimage' => '',
    'layout' => '_:default',
    'moduleclass_sfx' => '',
    'cache' => 0,
    'cache_time' => 900,
    'cachemode' => 'static',
    'module_tag' => 'div',
    'bootstrap_size' => 0,
    'header_tag' => 'h3',
    'header_class' => '',
    'style' => 0,
], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);

$res = $m->query("SELECT id FROM {$P}modules WHERE client_id = 0 AND module = 'mod_custom' AND title = 'Header' LIMIT 1");
$modId = $res && $res->num_rows ? (int) $res->fetch_row()[0] : 0;

if ($modId) {
    $st = $m->prepare("UPDATE {$P}modules SET content = ?, params = ?, position = 'title', module = 'mod_custom', published = 1, showtitle = 0, access = 1 WHERE id = ?");
    $st->bind_param('ssi', $content, $modParams, $modId);
    $st->execute();
    echo "модуль: обновлён id={$modId}\n";
} else {
    $ordering = (int) $m->query("SELECT IFNULL(MAX(ordering),0)+1 FROM {$P}modules WHERE position = 'title'")->fetch_row()[0];
    $st = $m->prepare("INSERT INTO {$P}modules (asset_id, title, note, content, ordering, position, published, module, access, showtitle, params, client_id, language) VALUES (0, 'Header', '', ?, ?, 'title', 1, 'mod_custom', 1, 0, ?, 0, '*')");
    $st->bind_param('sis', $content, $ordering, $modParams);
    $st->execute();
    $modId = (int) $m->insert_id;
    echo "модуль: создан id={$modId}\n";
}

/* ---------- 3. привязка к меню: только главная (home = 1) ---------------- */

$homeId = (int) $m->query("SELECT id FROM {$P}menu WHERE home = 1 AND client_id = 0 LIMIT 1")->fetch_row()[0];
$m->query("DELETE FROM {$P}modules_menu WHERE moduleid = {$modId}");
$m->query("INSERT INTO {$P}modules_menu (moduleid, menuid) VALUES ({$modId}, {$homeId})");
echo "привязка: только пункт меню id={$homeId} (главная); другие страницы добавит владелец\n";

echo "готово: модуль id={$modId}, позиция title\n";
