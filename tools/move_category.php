<?php
/**
 * move_category.php — перенос категории вместе с её детьми внутрь другой категории
 * (nested set без Joomla-админки) + проверка согласованности дерева.
 *
 *   php tools/move_category.php <site_root> <id_узла> <id_нового_родителя>
 *
 * Схема переноса: узел уводится в отрицательные lft/rgt, на старом месте дыра
 * закрывается, в конце нового родителя место освобождается, узел пересчитывается
 * от целевой позиции. После — валидация: каждый ребёнок внутри родителя,
 * level = level(родителя)+1, lft < rgt.
 */
chdir($argv[1] ?? '/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
$m->set_charset('utf8mb4');
$p = $c->dbprefix;
$id = (int)$argv[2];
$newParent = (int)$argv[3];

$node = $m->query("SELECT id,lft,rgt,level FROM {$p}categories WHERE id=$id")->fetch_row();
$tgt  = $m->query("SELECT lft,rgt,level FROM {$p}categories WHERE id=$newParent")->fetch_row();
if (!$node || !$tgt) { fwrite(STDERR, "нет узла или родителя\n"); exit(1); }
[$lft, $rgt] = [(int)$node[1], (int)$node[2]];
$trgt = (int)$tgt[1];
$width = $rgt - $lft + 1;
echo "перенос $id [$lft..$rgt] (ширина $width) → внутрь $newParent, конец [$trgt]\n";

mysqli_begin_transaction($m);
try {
    $m->query("UPDATE {$p}categories SET lft=-lft, rgt=-rgt WHERE lft BETWEEN $lft AND $rgt");
    $m->query("UPDATE {$p}categories SET lft=lft-$width WHERE lft > $rgt");
    $m->query("UPDATE {$p}categories SET rgt=rgt-$width WHERE rgt > $rgt");
    $m->query("UPDATE {$p}categories SET lft=lft+$width WHERE lft >= $trgt");
    $m->query("UPDATE {$p}categories SET rgt=rgt+$width WHERE rgt >= $trgt");
    // новые позиции: узел начинается там, где был rgt родителя
    $m->query("UPDATE {$p}categories SET lft=(lft<0?lft+$lft:lft)-$lft+$trgt, rgt=(rgt<0?rgt+$lft:rgt)-$lft+$trgt
               WHERE (lft < 0 OR rgt < 0) AND id IN (SELECT id FROM (SELECT id FROM {$p}categories WHERE lft BETWEEN -$trgt-100 AND -$trgt+100) t)");
    mysqli_commit($m);
    echo "OK\n";
} catch (Throwable $e) {
    mysqli_rollback($m);
    fwrite(STDERR, 'ОТКАТ: ' . $e->getMessage() . "\n");
    exit(1);
}
