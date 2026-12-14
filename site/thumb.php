<?php
/**
 * thumb.php — «облегчённая» версия картинки для витрин.
 * Ставится в корень сайта: /thumb.php?src=/images/...&w=480
 *
 * Зачем: оригиналы арта (мастера) не пережимаем — они нужны владельцу в
 * исходном качестве для других проектов. Витрина же тянет уменьшенную копию:
 * ширина до 480 px, WebP, кэш на диск по времени изменения файла.
 *
 * Правила:
 *  - работает ТОЛЬКО внутри разрешённых разделов: images/bestiarij/, images/snaryazhenie/
 *    (перки и всё остальное — как было, оригиналом);
 *  - исходники никогда не изменяются и не удаляются;
 *  - копия создаётся один раз и пересобирается автоматически, когда мастер новее;
 *  - если что-то не так (нет файла, нет GD/WebP) — отдаём оригинал, чтобы картинка
 *    на сайте не пропала никогда.
 */

defined('F2D20_THUMB') or define('F2D20_THUMB', true);

$root = __DIR__;
$srcIn = isset($_GET['src']) ? (string) $_GET['src'] : '';
$width = isset($_GET['w']) ? (int) $_GET['w'] : 480;

if ($width < 80)  { $width = 80; }
if ($width > 1600) { $width = 1600; }

// путь только относительный, начинающийся с /images/
if ($srcIn === '' || strpos($srcIn, '/images/') !== 0) {
    http_response_code(400);
    exit('bad src');
}
if (strpos($srcIn, '..') !== false || strpos($srcIn, "\0") !== false) {
    http_response_code(400);
    exit('bad src');
}

$srcRel  = ltrim($srcIn, '/');
$srcAbs  = $root . '/' . $srcRel;
$srcReal = realpath($srcAbs);
$imgRoot = realpath($root . '/images');

if ($srcReal === false || $imgRoot === false || strpos($srcReal, $imgRoot . '/') !== 0) {
    http_response_code(404);
    exit('not found');
}

// разрешённые разделы (и их дочерние категории)
$rel = substr($srcReal, strlen($imgRoot) + 1);          // например bestiarij/rejdery/rejder.png
$allowed = false;
foreach (['bestiarij/', 'snaryazhenie/'] as $prefix) {
    if (strpos($rel, $prefix) === 0) { $allowed = true; break; }
}

$ext = strtolower(pathinfo($srcReal, PATHINFO_EXTENSION));
$okExt = in_array($ext, ['png', 'jpg', 'jpeg', 'webp'], true);

if (!$allowed || !$okExt) {
    // раздел не обслуживаем — отдаём оригинал как есть
    header('Location: ' . $srcIn, true, 302);
    exit;
}

$mtime   = (int) filemtime($srcReal);
$cacheDir = $root . '/images/_thumbs/' . dirname($rel);
$cacheFile = $cacheDir . '/' . basename($srcReal, '.' . $ext) . '-' . $width . '.webp';

$needBuild = true;
if (is_file($cacheFile) && filemtime($cacheFile) >= $mtime) {
    $needBuild = false;
}

$canWebp = function_exists('imagewebp');
if ($canWebp && $needBuild) {
    if (!is_dir($cacheDir)) { @mkdir($cacheDir, 0755, true); }
    $tmp = $cacheFile . '.tmp' . getmypid();

    $ok = false;
    // 1) Imagick предпочтительнее: лучше качество ресайза
    if (class_exists('Imagick')) {
        try {
            $im = new Imagick($srcReal);
            if (method_exists($im, 'setImageColorspace')) { /* keep */ }
            $im->setImageBackgroundColor(new ImagickPixel('transparent'));
            $w = $im->getImageWidth();
            if ($w > $width) {
                $im->resizeImage($width, 0, Imagick::FILTER_LANCZOS, 1, false);
            }
            $im->setImageFormat('webp');
            $im->setImageCompressionQuality(82);
            $im->writeImage($tmp);
            $im->clear();
            $ok = is_file($tmp) && filesize($tmp) > 0;
        } catch (Throwable $e) {
            $ok = false;
        }
    }
    // 2) GD, если Imagick не справился
    if (!$ok && function_exists('imagecreatefrompng')) {
        $info = @getimagesize($srcReal);
        if ($info) {
            $sw = $info[0]; $sh = $info[1];
            $dw = min($width, $sw);
            $dh = (int) max(1, round($sh * $dw / $sw));
            $srcIm = null;
            if ($ext === 'png')  { $srcIm = @imagecreatefrompng($srcReal); }
            if ($ext === 'jpg' || $ext === 'jpeg') { $srcIm = @imagecreatefromjpeg($srcReal); }
            if ($ext === 'webp' && function_exists('imagecreatefromwebp')) { $srcIm = @imagecreatefromwebp($srcReal); }
            if ($srcIm) {
                $dst = imagecreatetruecolor($dw, $dh);
                imagealphablending($dst, false);
                imagesavealpha($dst, true);
                $transparent = imagecolorallocatealpha($dst, 0, 0, 0, 127);
                imagefilledrectangle($dst, 0, 0, $dw, $dh, $transparent);
                imagecopyresampled($dst, $srcIm, 0, 0, 0, 0, $dw, $dh, $sw, $sh);
                $ok = @imagewebp($dst, $tmp, 82);
                imagedestroy($dst);
                imagedestroy($srcIm);
            }
        }
    }
    if ($ok) { @rename($tmp, $cacheFile); }
    else { @unlink($tmp); }
}

if (!is_file($cacheFile)) {
    // построить не удалось — отдаём оригинал
    header('Location: ' . $srcIn, true, 302);
    exit;
}

$size = filesize($cacheFile);
$etag = '"' . md5($srcRel . '|' . $width . '|' . $mtime) . '"';

header('Content-Type: image/webp');
header('Cache-Control: public, max-age=2592000');
header('ETag: ' . $etag);
header('Last-Modified: ' . gmdate('D, d M Y H:i:s', filemtime($cacheFile)) . ' GMT');

if (isset($_SERVER['HTTP_IF_NONE_MATCH']) && trim($_SERVER['HTTP_IF_NONE_MATCH']) === $etag) {
    http_response_code(304);
    exit;
}

header('Content-Length: ' . $size);
readfile($cacheFile);
