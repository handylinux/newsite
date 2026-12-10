<?php
/**
 * cd_tokens.php — «БК» в текстах: найти и заменить на иконку кубика.
 *
 * На сайте боевой кубик пишется токеном {/CD} (плагин plg_content_f2d20 меняет его
 * на <img class="cd-icon">). Но в перенесённых текстах местами осталась аббревиатура
 * «БК» / «Б.К.» — на странице она читается как текст, а не как кубик.
 *
 * Что делает:
 *   • ищет «БК» отдельным словом (гибкости, коробки, ошибки — не трогает);
 *   • пропускает определение «…называют Боевыми Кубиками (БК) или {/CD}» — там
 *     аббревиатура уместна;
 *   • по умолчанию только показывает контексты, с --apply заменяет на {/CD}.
 *
 * Запуск на сервере:
 *   php /tmp/cd_tokens.php <site_root>            # посмотреть
 *   php /tmp/cd_tokens.php <site_root> --apply    # заменить
 */

$root  = rtrim($argv[1] ?? '', '/');
$apply = in_array('--apply', $argv, true);
if (!$root || !is_file($root . '/configuration.php')) {
    fwrite(STDERR, "usage: php cd_tokens.php <site_root> [--apply]\n");
    exit(1);
}
require $root . '/configuration.php';
$C = new JConfig();
$db = new mysqli($C->host, $C->user, $C->password, $C->db);
$db->set_charset('utf8mb4');
$P = $C->dbprefix;

// «БК» как отдельное слово: слева и справа не буква и не цифра.
$re = '/(?<![\p{L}\p{N}])(БК|Б\.\s?К\.)(?![\p{L}\p{N}])/u';

$res = $db->query("SELECT id, alias, title, introtext FROM {$P}content
                   WHERE state = 1 AND (introtext LIKE '%БК%' OR introtext LIKE '%Б.К.%')
                   ORDER BY id");
$found = 0;
$todo  = [];

while ($row = $res->fetch_assoc()) {
    $text = $row['introtext'];
    $hits = [];
    if (preg_match_all($re, $text, $m, PREG_OFFSET_CAPTURE)) {
        foreach ($m[0] as [$tok, $off]) {
            $before = substr($text, max(0, $off - 2), 2);
            $after  = substr($text, $off + strlen($tok), 2);
            // «(БК)» сразу после слова «кубик…» — это определение термина, не замена.
            if (str_contains($before, '(') && str_starts_with($after, ')')) {
                continue;
            }
            // контекст: без тегов, с запасом по краям (срез может разрезать тег)
            $charOff = mb_strlen(substr($text, 0, $off), 'UTF-8');   // байтовый сдвиг → символьный
            $raw = mb_substr($text, max(0, $charOff - 200), 420, 'UTF-8');
            $flat = preg_replace('/\s+/u', ' ', strip_tags($raw));
            if (!is_string($flat) || trim($flat) === '') {
                $flat = (string) preg_replace('/\s+/u', ' ', strip_tags((string) $raw));
            }
            $hits[] = trim(is_string($flat) ? $flat : '');
        }
    }
    if (!$hits) {
        continue;
    }
    $found += count($hits);
    $todo[$row['id']] = preg_replace($re, '{/CD}', $text, -1, $cnt);
    echo "id={$row['id']} «{$row['title']}» — вхождений: " . count($hits) . "\n";
    foreach ($hits as $h) {
        echo "   … {$h} …\n";
    }
}

echo "\nвсего к замене: {$found} в " . count($todo) . " статьях\n";
if (!$apply || !$todo) {
    echo $apply ? "нечего менять\n" : "ничего не менял (для замены: --apply)\n";
    exit(0);
}

$done = 0;
foreach ($todo as $id => $new) {
    $st = $db->prepare("UPDATE {$P}content SET introtext = ?, modified = UTC_TIMESTAMP() WHERE id = ?");
    $st->bind_param('si', $new, $id);
    if ($st->execute()) {
        $done++;
    } else {
        fwrite(STDERR, "id={$id}: " . $st->error . "\n");
    }
}
echo "заменено статей: {$done}\n";
shell_exec("find {$root}/cache -name '*.php' -delete 2>/dev/null");
shell_exec("find {$root}/administrator/cache -name '*.php' -delete 2>/dev/null");
echo "кэш сброшен\n";
