<?php
// _set_tables.php <payload.json> [site_root]
// Переписать таблицу свойств в статье расх. материалов (thead+tbody) и поле f2_effect.
// payload: {"<id>": {"table": "<thead>…</thead><tbody>…</tbody>", "effect": "…"}}
// Дополнительно: у статей еды (catid 30) убирает дублирующий блок .consumable-desc —
// там описание уже стоит в штатной вёрстке «арт слева + текст справа».
chdir($argv[2] ?? '/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$C = new JConfig();
$m = new mysqli($C->host, $C->user, $C->password, $C->db);
if ($m->connect_error) { fwrite(STDERR, 'БД: ' . $m->connect_error . PHP_EOL); exit(1); }
$m->set_charset('utf8mb4');
$p = $C->dbprefix;
$data = json_decode(file_get_contents($argv[1]), true);
$upd  = $m->prepare("UPDATE {$p}content SET introtext = ?, modified = NOW() WHERE id = ?");
$upf  = $m->prepare("UPDATE {$p}fields_values SET value = ? WHERE item_id = ? AND field_id = (SELECT id FROM {$p}fields WHERE name='f2_effect')");
$done = 0; $tbl = 0; $no = [];
foreach ($data as $id => $row) {
    $id = (int)$id;
    $r = $m->query("SELECT introtext, catid FROM {$p}content WHERE id = $id");
    if (!$r || !$c = $r->fetch_row()) { $no[] = $id; continue; }
    $t = $c[0]; $cat = (int)$c[1];
    $new = preg_replace('#(<table class="amod bt-able">)(.*?)(</table>)#s', '${1}' . str_replace('$','\\$',$row['table']) . '${3}', $t, 1, $cnt);
    if ($cnt) $tbl++;
    if ($cat === 30) {
        $t = $new;
        $new = preg_replace('#<div class="consumable-desc">.*?</div></div>#s', '', $t, 1);
    }
    $upd->bind_param('si', $new, $id);
    $upd->execute();
    if (isset($row['effect']) && $row['effect'] !== '') {
        $upf->bind_param('si', $row['effect'], $id);
        $upf->execute();
    }
    $done++;
}
echo 'обновлено статей: ' . $done . ', таблиц заменено: ' . $tbl . PHP_EOL;
if ($no) echo 'нет статьи: ' . implode(',', $no) . PHP_EOL;
shell_exec('rm -rf ' . getcwd() . '/cache/com_content/*');
echo "кэш сброшен" . PHP_EOL;
