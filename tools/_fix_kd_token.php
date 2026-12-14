<?php
/**
 * «КД» → {/CD} в текстах статей бестиария.
 * В исходных данных бестиария (traits.json) «КД» означает боевой кубик; в статью
 * должно попадать токеном {/CD}, который плагин рисует иконкой. Заменяем только
 * «число + КД» — то есть урон и количество кубиков, а не случайные буквы.
 * Запуск: php _fix_kd_token.php [apply]
 */
$root='/home/c54016/fallout2d20.na4u.ru/www'; require $root.'/configuration.php';
$apply = in_array('apply', $argv ?? [], true);
$c=new JConfig(); $db=new mysqli($c->host,$c->user,$c->password,$c->db,3306); if($db->connect_errno){exit(1);} $db->set_charset('utf8mb4');
$p=$c->dbprefix;
$r=$db->query("SELECT c.id,c.title,c.introtext FROM {$p}content c JOIN {$p}categories k ON k.id=c.catid
 WHERE (k.path='bestiarij' OR k.path LIKE 'bestiarij/%') ORDER BY c.id");
$todo=[];
while($a=$r->fetch_assoc()){
  $new = preg_replace('/(\d+)\s*КД(?![\p{L}])/u', '$1 {/CD}', $a['introtext'], -1, $cnt);
  if($cnt>0) $todo[]=['id'=>(int)$a['id'],'title'=>$a['title'],'old'=>$a['introtext'],'new'=>$new,'n'=>$cnt];
}
foreach($todo as $t) printf("#%d %-34s замен: %d\n", $t['id'], mb_substr($t['title'],0,33), $t['n']);
printf("статей: %d, замен всего: %d\n", count($todo), array_sum(array_column($todo,'n')));
if(!$apply){ echo "отчёт. для записи: php _fix_kd_token.php apply\n"; exit; }
$upd=$db->prepare("UPDATE {$p}content SET introtext=? WHERE id=? AND introtext=?");
$ok=0;$bad=0;
foreach($todo as $t){ $upd->bind_param('sis',$t['new'],$t['id'],$t['old']);
  if($upd->execute() && $upd->affected_rows===1) $ok++; else { $bad++; echo "НЕ ЗАПИСАНО #{$t['id']}\n"; } }
echo "записано: $ok, не удалось: $bad\n";
