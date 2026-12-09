<?php
/**
 * check_category_tree.php — проверка согласованности nested set в #__categories.
 *   php tools/check_category_tree.php <site_root>
 * Ловит: дыры/наложения в lft/rgt, ребёнка вне диапазона родителя, неверный level.
 * Перенос категорий делаем вручную (UPDATE lft/rgt/parent_id/level), затем этот скрипт.
 */
chdir($argv[1] ?? '/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
$m->set_charset('utf8mb4');
$p = $c->dbprefix;
$rows = [];
foreach ($m->query("SELECT id,parent_id,level,lft,rgt,alias,title FROM {$p}categories ORDER BY lft") as $r) $rows[$r['id']] = $r;
$bad = 0;
// lft должны быть уникальны и идти подряд 0..2N-1 (ни дыр, ни наложений)
$seen = [];
foreach ($rows as $id => $r) {
    $l = (int)$r['lft']; $rr = (int)$r['rgt'];
    if (isset($seen[$l])) { echo "одинаковый lft=$l у $id и {$seen[$l]}\n"; $bad++; }
    if (isset($seen[$rr])) { echo "одинаковый rgt=$rr у $id и {$seen[$rr]}\n"; $bad++; }
    $seen[$l] = $seen[$rr] = $id;
    if ($l >= $rr) { echo "пустой диапазон у $id ({$r['alias']})\n"; $bad++; }
}
for ($i = 0, $n = count($rows) * 2; $i < $n; $i++) if (!isset($seen[$i])) { echo "дыра в нумерации: нет позиции $i\n"; $bad++; break; }
foreach ($rows as $id => $r) {
    if ($r['parent_id']) {
        $par = $rows[$r['parent_id']] ?? null;
        if (!$par) { echo "нет родителя {$r['parent_id']} у $id\n"; $bad++; continue; }
        if ($r['lft'] < $par['lft'] || $r['rgt'] > $par['rgt']) { echo "$id ({$r['alias']}) вне диапазона родителя {$r['parent_id']}\n"; $bad++; }
        if ((int)$r['level'] !== (int)$par['level'] + 1) { echo "level $id = {$r['level']}, у родителя {$par['level']}\n"; $bad++; }
    } elseif ((int)$r['level'] !== 0) { echo "корень $id с level {$r['level']}\n"; $bad++; }
}
$max = max(array_column($rows, 'rgt'));
echo count($rows), " узлов, максимум rgt=$max, проблем: $bad\n";
exit($bad ? 1 : 0);
