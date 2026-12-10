<?php
/**
 * fix_hero_attrs.php — починка разметки шапки после неудачной подстановки превью:
 *   src="/images/hero/x.webploading="lazy" decoding="async" "  →
 *   src="/images/hero/x.webp" loading="lazy" decoding="async"
 * Запуск: php /tmp/fix_hero_attrs.php <site_root> [--dry]
 */
$root = rtrim($argv[1] ?? '', '/');
$dry  = in_array('--dry', $argv, true);
$cfg = file_get_contents($root . '/configuration.php');
$g = function ($n) use ($cfg) { return preg_match('/\$' . $n . "\s*=\s*'([^']*)'/", $cfg, $m) ? $m[1] : ''; };
$db = new mysqli($g('host'), $g('user'), $g('password'), $g('db'));
$db->set_charset('utf8mb4');
$p = $g('dbprefix');

$res = $db->query("SELECT id, alias, introtext FROM {$p}content WHERE introtext LIKE '%webploading%'");
$stmt = $db->prepare("UPDATE {$p}content SET introtext = ? WHERE id = ?");
$n = 0;
while ($row = $res->fetch_assoc()) {
    $new = preg_replace('#(src="/images/hero/[^"]*?\.webp)loading="lazy" decoding="async" "#i',
                        '$1" loading="lazy" decoding="async"', $row['introtext'], 1, $cnt);
    if (!$cnt) { echo "  ? {$row['alias']} — шаблон не совпал\n"; continue; }
    if ($dry) { echo "  (dry) {$row['alias']}\n"; $n++; continue; }
    $stmt->bind_param('si', $new, $row['id']);
    $stmt->execute();
    $n++;
}
echo ($dry ? '(dry) ' : '') . "починено: $n\n";
if (!$dry) {
    foreach (glob($root . '/cache/*', GLOB_ONLYDIR) ?: [] as $d) { array_map('unlink', glob($d . '/*.{php,js,css,html}', GLOB_BRACE) ?: []); }
    echo "кэш сброшен\n";
}
