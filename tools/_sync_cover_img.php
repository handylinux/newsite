<?php
/**
 * _sync_cover_img.php — картинка в блоке «картинка + описание» = картинка витрины.
 *
 * Правило владельца: если у статьи есть картинка для превью, в статье стоит ОНА ЖЕ.
 * Превью каталога берётся из поля «Изображения и ссылки» → image_intro (так его читают
 * blog_origins.php и др.), а в тексте статьи исторически лежал другой файл.
 *
 * Скрипт: для каждой статьи, где image_intro не пуст и отличается от <img> в тексте,
 * подставляет src (и alt не трогает) из image_intro. Путь приводится к абсолютному.
 *
 * Запуск: php tools/_sync_cover_img.php [--dry] [--apply] [catid,catid]
 */
chdir('/home/c54016/fallout2d20.na4u.ru/www');
require 'configuration.php';
$c = new JConfig();
$m = new mysqli($c->host, $c->user, $c->password, $c->db);
if ($m->connect_error) { fwrite(STDERR, 'ERR ' . $m->connect_error . PHP_EOL); exit(1); }
$m->set_charset('utf8mb4');

$dry = !in_array('--apply', $argv, true);
$cats = '13,14,27,29,30,31,32,33,34,35,36,38,39,41,42,43,44,45,46,47,48,50,51,52';
foreach ($argv as $a) { if (preg_match('/^[\d,]+$/', $a)) { $cats = $a; } }

$r = $m->query("SELECT id, catid, alias, images, introtext FROM jos_content
                WHERE catid IN ($cats) AND state=1 ORDER BY catid, id");
$n = 0;
while ($x = $r->fetch_assoc()) {
    $im = json_decode((string) $x['images'], true);
    $intro = trim((string) ($im['image_intro'] ?? ''));
    if ($intro === '') { continue; }
    if ($intro[0] !== '/') { $intro = '/' . ltrim($intro, '/'); }
    if (!preg_match('#<img[^>]*src="([^"]+)"#i', $x['introtext'], $mm)) { continue; }
    if ($mm[1] === $intro) { continue; }
    $new = str_replace('src="' . $mm[1] . '"', 'src="' . $intro . '"', $x['introtext']);
    $n++;
    printf("%s кат.%-3d %-38s %s → %s\n", $dry ? '[dry]' : '[go] ', $x['catid'], $x['alias'], $mm[1], $intro);
    if (!$dry) {
        $st = $m->prepare('UPDATE jos_content SET introtext=? WHERE id=?');
        $st->bind_param('si', $new, $x['id']);
        $st->execute();
    }
}
echo ($dry ? '[dry] ' : '[apply] ') . "статей: $n\n";
