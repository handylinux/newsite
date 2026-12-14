<?php
/**
 * Починка арта в статьях бестиария.
 *
 * Что делает: в тексте статьи находит блок картинки и подставляет путь к мастеру
 * из images/<путь категории>/<алиас>.<ext> — только если файл реально есть на диске.
 * Ничего другого в тексте не меняет: таблицы, особенности, лор остаются байт в байт.
 *
 * Запуск:  php fix_bestiary_hero.php          — только отчёт, без записи
 *          php fix_bestiary_hero.php apply    — запись (с проверкой, что текст не изменился)
 */

$root = '/home/c54016/fallout2d20.na4u.ru/www';
require $root . '/configuration.php';

$apply = in_array('apply', $argv ?? [], true);

$cfg = new JConfig();
$db = new mysqli($cfg->host, $cfg->user, $cfg->password, $cfg->db, 3306);
if ($db->connect_errno) {
    fwrite(STDERR, "db: " . $db->connect_error . PHP_EOL);
    exit(1);
}
$db->set_charset('utf8mb4');
$pfx = $cfg->dbprefix;

// ── категории бестиария (корень + все потомки) ──────────────────────────────
$cats = [];
$res = $db->query("SELECT id, parent_id, alias, path FROM {$pfx}categories WHERE extension='com_content'");
while ($r = $res->fetch_assoc()) {
    $cats[(int) $r['id']] = $r;
}
function catPath(array $cats, int $id): string
{
    $parts = [];
    while (isset($cats[$id])) {
        array_unshift($parts, $cats[$id]['alias']);
        $id = (int) $cats[$id]['parent_id'];
        if (count($parts) > 8) {
            break;
        }
    }
    return implode('/', $parts);
}

$bestiary = [];
foreach ($cats as $id => $c) {
    $p = $c['path'];
    if ($p === 'bestiarij' || strpos($p, 'bestiarij/') === 0) {
        $bestiary[$id] = $c;
    }
}
echo 'категорий бестиария: ' . count($bestiary) . PHP_EOL;

// ── статьи ──────────────────────────────────────────────────────────────────
$ids = implode(',', array_map('intval', array_keys($bestiary)));
$sql = "SELECT id, alias, title, catid, introtext, `fulltext` FROM {$pfx}content
        WHERE catid IN ($ids) AND state >= 0 ORDER BY catid, id";
$res = $db->query($sql);

$exts = ['png', 'webp', 'jpg', 'jpeg'];
$stat = ['всего' => 0, 'есть файл' => 0, 'нет файла' => 0, 'правка' => 0, 'уже с картинкой' => 0, 'пропуск' => 0];
$rows = [];
$todo = [];

while ($a = $res->fetch_assoc()) {
    $stat['всего']++;
    $catPath = catPath($cats, (int) $a['catid']);
    $imgDir   = 'images/' . $catPath;

    $rel = null;
    foreach ($exts as $e) {
        $try = $imgDir . '/' . $a['alias'] . '.' . $e;
        if (is_file($root . '/' . $try)) {
            $rel = $try;
            break;
        }
    }

    $intro = (string) $a['introtext'];
    $full  = (string) $a['fulltext'];

    $hasEmpty = (bool) preg_match('~<div class="bst-hero-empty"[^>]*>\s*</div>~u', $intro);
    $hasImg   = (bool) preg_match('~<div class="hero-img">.*?</div>~su', $intro);
    $hasImgFull = (bool) preg_match('~<div class="hero-img">.*?</div>~su', $full);

    $state = $rel ? 'есть файл' : 'нет файла';
    $stat[$state]++;

    if ($rel && ($hasEmpty || $hasImg)) {
        $stat['правка']++;
        $new = '<div class="hero-img"><img alt="' . htmlspecialchars($a['title'], ENT_QUOTES, 'UTF-8')
             . '" src="/thumb.php?src=/' . $rel . '&w=1200" loading="lazy" decoding="async"></div>';
        $todo[] = ['id' => (int) $a['id'], 'intro' => $intro, 'full' => $full, 'new' => $new,
                   'alias' => $a['alias'], 'title' => $a['title'], 'rel' => $rel, 'cat' => $catPath,
                   'had' => $hasEmpty ? 'пустая рамка' : 'старая ссылка'];
    } elseif ($rel && !$hasEmpty && !$hasImg && $hasImgFull) {
        $stat['пропуск']++; // картинка во fulltext — не наш случай, не трогаем
    }
}

echo 'итог: ' . PHP_EOL;
foreach ($stat as $k => $v) {
    echo '  ' . $k . ': ' . $v . PHP_EOL;
}
echo PHP_EOL . 'к правке: ' . count($todo) . PHP_EOL;
foreach ($todo as $t) {
    printf("  #%d %-34s %-46s %s\n", $t['id'], mb_substr($t['title'], 0, 33), $t['rel'], $t['had']);
}

if (!$apply) {
    echo PHP_EOL . 'это отчёт. для записи: php ' . basename(__FILE__) . ' apply' . PHP_EOL;
    exit(0);
}

// ── запись ──────────────────────────────────────────────────────────────────
$done = 0; $fail = 0;
$upd = $db->prepare("UPDATE {$pfx}content SET introtext = ? WHERE id = ? AND introtext = ?");
foreach ($todo as $t) {
    $new = preg_replace('~<div class="bst-hero-empty"[^>]*>\s*</div>~u', $t['new'], $t['intro'], 1);
    $new = preg_replace('~<div class="hero-img">.*?</div>~su', $t['new'], $new, 1);
    $upd->bind_param('sis', $new, $t['id'], $t['intro']);
    if ($upd->execute() && $upd->affected_rows === 1) {
        $done++;
    } else {
        $fail++;
        echo 'НЕ ЗАПИСАНО #' . $t['id'] . ' ' . $t['title'] . PHP_EOL;
    }
}
echo PHP_EOL . 'записано: ' . $done . ', не удалось: ' . $fail . PHP_EOL;
