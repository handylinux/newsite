<?php
/**
 * Витрина карточек для «Блога категории» (com_content/category).
 * Joomla 5 · Helix Ultimate.
 *
 * Путь: templates/shaper_helixultimate/html/com_content/category/blog_showcase.php
 * Подключается автоматически из blog.php-диспетчера ТОЛЬКО когда в
 * «Классе страницы» пункта меню есть слово vitrina. Нативный вывод
 * без класса не меняется вообще.
 *
 * Карточка: PNG по алиасу статьи из папки картинок → заголовок-ссылка →
 * кнопка «Подробнее» со шевроном (глобальные .wrapper/.cta, Раздел A custom.css).
 * Папка картинок: images/weapons по умолчанию; переопределяется словом
 * folder-<имя> в «Классе страницы» (vitrina folder-bronya → images/bronya).
 * PNG с алиасом статьи не найден (проверка file_exists) — рисуется заглушка.
 *
 * Настройки пункта меню — РОДНЫЕ БЛОГОВЫЕ: колонки, число статей,
 * сортировка, пагинация. Рекомендуемые значения — см. README (Раздел «Витрина»).
 * Стили: custom.css, Раздел D (.vitrina / .v-grid / .v-card).
 * Нативный blog.php ядра не изменяется; подкатегории в витрине не выводятся —
 * для них свои пункты меню.
 */

defined('_JEXEC') or die;

use Joomla\CMS\Factory;
use Joomla\CMS\HTML\HTMLHelper;
use Joomla\CMS\Language\Text;
use Joomla\CMS\Router\Route;
use Joomla\Component\Content\Site\Helper\RouteHelper;

/** @var \Joomla\Component\Content\Site\View\Category\HtmlView $this */

$app = Factory::getApplication();
$sfx = (string) $this->params->get('pageclass_sfx', '');
$htag = $this->params->get('show_page_heading') ? 'h2' : 'h1';

// Папка картинок витрины: images/weapons по умолчанию, folder-<имя> переопределяет.
$folder = 'images/weapons';
if (preg_match('/(^|\s)folder-([a-z0-9\-_]+)(\s|$)/i', $sfx, $m)) {
    $folder = 'images/' . $m[2];
}

// Блоговый вид раздаёт статьи тремя массивами (leading / intro / links):
// собираем всё вместе в порядке блоговых настроек.
$cards = array_merge(
    is_array($this->lead_items ?? null) ? $this->lead_items : [],
    is_array($this->intro_items ?? null) ? $this->intro_items : [],
    is_array($this->link_items ?? null) ? $this->link_items : []
);

// Шеврон кнопки «Подробнее» — тот же SVG, что в плитках категорий (default_items.php).
$vArrow = '<svg width="36px" height="23px" viewBox="0 0 66 43" version="1.1" xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" aria-hidden="true">'
    . '<g stroke="none" stroke-width="1" fill="none" fill-rule="evenodd">'
    . '<path class="one" d="M40.1543933,3.89485454 L43.9763149,0.139296592 C44.1708311,-0.0518420739 44.4826329,-0.0518571125 44.6771675,0.139262789 L65.6916134,20.7848311 C66.0855801,21.1718824 66.0911863,21.8050225 65.704135,22.1989893 C65.7000188,22.2031791 65.6958657,22.2073326 65.6916762,22.2114492 L44.677098,42.8607841 C44.4825957,43.0519059 44.1708242,43.0519358 43.9762853,42.8608513 L40.1545186,39.1069479 C39.9575152,38.9134427 39.9546793,38.5968729 40.1481845,38.3998695 C40.1502893,38.3977268 40.1524132,38.395603 40.1545562,38.3934985 L56.9937789,21.8567812 C57.1908028,21.6632968 57.193672,21.3467273 57.0001876,21.1497035 C56.9980647,21.1475418 56.9959223,21.1453995 56.9937605,21.1432767 L40.1545208,4.60825197 C39.9574869,4.41477773 39.9546013,4.09820839 40.1480756,3.90117456 C40.1501626,3.89904911 40.1522686,3.89694235 40.1543933,3.89485454 Z" fill="#FFFFFF"></path>'
    . '<path class="two" d="M20.1543933,3.89485454 L23.9763149,0.139296592 C24.1708311,-0.0518420739 24.4826329,-0.0518571125 24.6771675,0.139262789 L45.6916134,20.7848311 C46.0855801,21.1718824 46.0911863,21.8050225 45.704135,22.1989893 C45.7000188,22.2031791 45.6958657,22.2073326 45.6916762,22.2114492 L24.677098,42.8607841 C24.4825957,43.0519059 24.1708242,43.0519358 23.9762853,42.8608513 L20.1545186,39.1069479 C19.9575152,38.9134427 19.9546793,38.5968729 20.1481845,38.3998695 C20.1502893,38.3977268 20.1524132,38.395603 20.1545562,38.3934985 L36.9937789,21.8567812 C37.1908028,21.6632968 37.193672,21.3467273 37.0001876,21.1497035 C36.9980647,21.1475418 36.9959223,21.1453995 36.9937605,21.1432767 L20.1545208,4.60825197 C19.9574869,4.41477773 19.9546013,4.09820839 20.1480756,3.90117456 C20.1501626,3.89904911 20.1522686,3.89694235 20.1543933,3.89485454 Z" fill="#FFFFFF"></path>'
    . '<path class="three" d="M0.154393339,3.89485454 L3.97631488,0.139296592 C4.17083111,-0.0518420739 4.48263286,-0.0518571125 4.67716753,0.139262789 L25.6916134,20.7848311 C26.0855801,21.1718824 26.0911863,21.8050225 25.704135,22.1989893 C25.7000188,22.2031791 25.6958657,22.2073326 25.6916762,22.2114492 L4.67709797,42.8607841 C4.48259567,43.0519059 4.17082418,43.0519358 3.97628526,42.8608513 L0.154518591,39.1069479 C-0.0424848215,38.9134427 -0.0453206733,38.5968729 0.148184538,38.3998695 C0.150289256,38.3977268 0.152413239,38.395603 0.154556228,38.3934985 L16.9937789,21.8567812 C17.1908028,21.6632968 17.193672,21.3467273 17.0001876,21.1497035 C16.9980647,21.1475418 16.9959223,21.1453995 16.9937605,21.1432767 L0.15452076,4.60825197 C-0.0425130651,4.41477773 -0.0453986756,4.09820839 0.148075568,3.90117456 C0.150162624,3.89904911 0.152268631,3.89694235 0.154393339,3.89485454 Z" fill="#FFFFFF"></path>'
    . '</g></svg>';

// Заглушка, если PNG с алиасом статьи не найден в папке картинок.
$vPlaceholder = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" viewBox="0 0 16 16" aria-hidden="true">'
    . '<path d="M6.002 5.5a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0"/>'
    . '<path d="M2.002 1a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V3a2 2 0 0 0-2-2h-12zm12 1a1 1 0 0 1 1 1v6.5l-3.777-1.947a.5.5 0 0 0-.577.093l-3.71 3.71-2.66-1.772a.5.5 0 0 0-.63.062L1.002 12V3a1 1 0 0 1 1-1h12z"/>'
    . '</svg>';

$vReadMore = 'Подробнее';

// Маркер карточки «картинка + текст статьи» (img+fulltext-N, img-fulltext-N,
// img_fulltext_N — разделители нормализуются): карточка без CTA, в теле — таблица
// рецепта из текста статьи. Маркер и число столбцов разбирает blog.php,
// здесь только спрашиваем, включён ли он.
$vImgFull = false;
foreach ((array) ($sfxWords ?? []) as $vWord) {
    if (function_exists('helix_vitrina_is_imgfulltext') && helix_vitrina_is_imgfulltext($vWord)) {
        $vImgFull = true;
        break;
    }
}
?>

<div class="com-content-category-blog blog vitrina <?php echo $this->escape($sfx); ?>">
    <?php if ($this->params->get('show_page_heading')) : ?>
        <div class="page-header">
            <h1> <?php echo $this->escape($this->params->get('page_heading')); ?> </h1>
        </div>
    <?php endif; ?>

    <?php if ($this->params->get('show_category_title', 1)) : ?>
        <<?php echo $htag; ?>>
            <?php echo $this->escape($this->category->title); ?>
        </<?php echo $htag; ?>>
    <?php endif; ?>

    <?php if ($this->params->get('show_description', 1) && $this->category->description) : ?>
        <div class="category-desc clearfix">
            <?php echo HTMLHelper::_('content.prepare', $this->category->description, '', 'com_content.categories'); ?>
        </div>
    <?php endif; ?>

    <?php if (empty($cards)) : ?>
        <?php if ($this->params->get('show_no_articles', 1)) : ?>
            <div class="alert alert-info">
                <span class="icon-info-circle" aria-hidden="true"></span>
                <span class="visually-hidden"><?php echo Text::_('INFO'); ?></span>
                <?php echo Text::_('COM_CONTENT_NO_ARTICLES'); ?>
            </div>
        <?php endif; ?>
    <?php else : ?>
        <div class="v-grid">
            <?php foreach ($cards as $item) : ?>
                <?php
                $link = Route::_(RouteHelper::getArticleRoute($item->slug, $item->catid, $item->language));
                // Порядок поиска картинки карточки:
                //   1) готовое превью images/cards/<алиас>.webp (240 px — его и грузим);
                //   2) PNG по алиасу в папке витрины (старые разделы);
                //   3) первое <img> из introtext статьи (каталоги держат фото в тексте).
                // Текст статьи для карточки: только таблица (.hstat-table),
                // чтобы не дублировать заголовок и картинку карточки.
                $vBody = '';
                if ($vImgFull) {
                    $vRaw = (string) $item->introtext . (string) $item->fulltext;
                    if (preg_match('#<table[^>]*class="[^"]*hstat-table[^"]*"[^>]*>.*?</table>#is', $vRaw, $vMT)) {
                        $vBody = $vMT[0];
                    }
                }

                // Портрет ищем ПО ПОЛНОМУ ПУТИ КАТЕГОРИИ, повторяя дерево Joomla:
                //   10-мм пистолет (снаряжение → оружие → стрелковое оружие)
                //   → images/snaryazhenie/oruzhie/strelkovoe-oruzhie/10-mm-pistolet.png
                //   Житель убежища (бестиарий → жители пустоши)
                //   → images/bestiarij/zhiteli-pustoshi/zhitel-ubezhishcha.png
                // Так одинаковые имена из разных разделов (перк «Стрелок» и NPC
                // «Стрелок») физически не могут перепутаться.
                // Внутри папки первой смотрим точный алиас, потом «мягкое» совпадение
                // (10mm-pistol.png ≈ 10-mm-pistolet) — папка уже ограничена категорией,
                // поэтому это безопасно.
                // Дальше: папка из пункта меню (folder-<имя>), легаси images/cards/,
                // первое <img> из текста (кроме служебных), заглушка.
                $catPath  = trim((string) ($this->category->path ?? ''), '/');
                $isBestiary = ($catPath !== '' && strpos($catPath . '/', 'bestiarij/') === 0);
                $dirs = [];
                if ($catPath !== '') {
                    $dirs[] = 'images/' . $catPath;
                }
                if (!$isBestiary) {
                    $dirs[] = $folder;
                }
                $exts = ['png', 'webp', 'jpg', 'jpeg']; // PNG главнее: рабочий формат владельца (прозрачный фон)
                $norm = static function (string $v): string {
                    return strtolower(preg_replace('/[^a-z0-9]+/i', '', $v));
                };
                $src  = '';
                $path = '';
                foreach ($dirs as $dir) {
                    $dir  = rtrim($dir, '/');
                    $absD = JPATH_ROOT . '/' . $dir;
                    if (!is_dir($absD)) {
                        continue;
                    }
                    // 1) точный алиас статьи
                    foreach ($exts as $ext) {
                        if (is_file($absD . '/' . $item->alias . '.' . $ext)) {
                            $src  = '/' . $dir . '/' . $item->alias . '.' . $ext;
                            $path = $absD . '/' . $item->alias . '.' . $ext;
                            break 2;
                        }
                    }
                    // 2) мягкое совпадение имени файла с алиасом
                    $want = $norm($item->alias);
                    foreach ((array) scandir($absD) as $f) {
                        $ff = (string) $f;
                        if ($ff === '.' || $ff === '..') {
                            continue;
                        }
                        $pi = pathinfo($ff);
                        if (!in_array(strtolower($pi['extension'] ?? ''), $exts, true)) {
                            continue;
                        }
                        if ($norm($pi['filename'] ?? '') === $want) {
                            $src  = '/' . $dir . '/' . $ff;
                            $path = $absD . '/' . $ff;
                            break 2;
                        }
                    }
                }
                // Защита от чужого арта: у бестиария картинка должна физически
                // лежать внутри images/bestiarij/ — ссылка «наружу» игнорируется,
                // иначе совпавший алиас (перк «Стрелок», происхождение «Синт»)
                // подставит в карточку существа чужой рисунок.
                if ($path !== '' && $isBestiary) {
                    $real = realpath($path);
                    $base = realpath(JPATH_ROOT . '/images/bestiarij');
                    if ($real === false || $base === false || strpos($real, $base . '/') !== 0) {
                        $src  = '';
                        $path = '';
                    }
                }

                // Витрина показывает ОБЛЕГЧЁННУЮ копию (thumb.php) для бестиария и
                // снаряжения: мастер-оригинал не пережимаем, он нужен владельцу как есть.
                // Остальные разделы (перки и прочее) — без изменений, оригиналом.
                $srcOut = $src;
                if ($path !== '') {
                    $relPath = ltrim(str_replace('\\', '/', str_replace(JPATH_ROOT, '', $path)), '/');
                    if (preg_match('#^images/(bestiarij|snaryazhenie)/#', $relPath)) {
                        $srcOut = '/thumb.php?src=/' . $relPath . '&w=480';
                    }
                }

                // Легаси-плоская папка: только там, где нет категорийного совпадения.
                if ($path === '' && !$isBestiary && is_file(JPATH_ROOT . '/images/cards/' . $item->alias . '.webp')) {
                    $src  = '/images/cards/' . $item->alias . '.webp';
                    $path = JPATH_ROOT . '/images/cards/' . $item->alias . '.webp';
                }
                if ($path === '' && preg_match('#<img[^>]+src="([^"]+)"#i', (string) $item->introtext, $mImg)) {
                    $inline = $mImg[1];
                    if (!preg_match('#(?:^|/)(?:CD\.png|perks/images/default\.)#i', $inline)) {
                        $inlinePath = JPATH_ROOT . '/' . ltrim($inline, '/');
                        if (is_file($inlinePath)) {
                            $src  = $inline;
                            $path = $inlinePath;
                        }
                    }
                }
                ?>
                <?php
                // Крупные противники показываются крупнее: карта масштаба лежит в
                // /vitrina-scale.json (алиас → множитель высоты кадра, 1.0 = как все).
                if (!isset($GLOBALS['vScaleMap'])) {
                    $GLOBALS['vScaleMap'] = [];
                    $scaleFile = JPATH_ROOT . '/vitrina-scale.json';
                    if (is_file($scaleFile)) {
                        $scaleTmp = json_decode(@file_get_contents($scaleFile), true);
                        if (is_array($scaleTmp)) {
                            foreach ($scaleTmp as $sk => $sv) {
                                if ($sk !== '' && $sk[0] !== '_' && is_numeric($sv)) {
                                    $GLOBALS['vScaleMap'][(string) $sk] = (float) $sv;
                                }
                            }
                        }
                    }
                }
                $vScale = isset($GLOBALS['vScaleMap'][$item->alias])
                    ? max(0.5, min(3.0, (float) $GLOBALS['vScaleMap'][$item->alias]))
                    : 1.0;
                ?>
                <div class="v-card">
                    <h3 class="v-card__title">
                        <a href="<?php echo $link; ?>"><?php echo $this->escape($item->title); ?></a>
                    </h3>

                    <div class="v-card__media"<?php if ($vScale != 1.0) : ?> style="aspect-ratio:1/<?php echo rtrim(rtrim(number_format(0.65 * $vScale, 3, '.', ''), '0'), '.'); ?>"<?php endif; ?>>
                        <?php if (is_file($path)) : ?>
                        <a href="<?php echo $link; ?>">
                            <img class="v-card__img"
                                 src="<?php echo $this->escape($srcOut); ?>"
                                 alt="<?php echo $this->escape($item->title); ?>"
                                 width="240" height="240"
                                 loading="lazy" decoding="async">
                        </a>
                        <?php else : ?>
                        <a class="v-card__img v-card__img--empty" href="<?php echo $link; ?>"
                           aria-label="<?php echo $this->escape($item->title); ?>" tabindex="-1"><?php echo $vPlaceholder; ?></a>
                        <?php endif; ?>
                    </div>

                    <?php if ($vImgFull && $vBody !== '') : ?>
                    <div class="v-card__body"><?php echo $vBody; ?></div>
                    <?php endif; ?>

                    <?php if (!$vImgFull) : ?>
                    <div class="wrapper">
                        <a class="cta" href="<?php echo $link; ?>">
                            <span><?php echo $this->escape($vReadMore); ?></span>
                            <span><?php echo $vArrow; ?></span>
                        </a>
                    </div>
                    <?php endif; ?>
                </div>
            <?php endforeach; ?>
        </div>
    <?php endif; ?>

    <?php // Подкатегории в витрине не выводятся — для них свои пункты меню. ?>

    <?php // Если диспетчер показал все материалы, страниц нет — счётчик не выводим. ?>
    <?php if (empty($f2d20ShowAll) && ($this->params->def('show_pagination', 1) == 1 || ($this->params->get('show_pagination') == 2)) && ($this->pagination->pagesTotal > 1)) : ?>
        <div class="com-content-category-blog__navigation w-100 v-pagination">
            <?php if ($this->params->def('show_pagination_results', 1)) : ?>
                <p class="com-content-category-blog__counter counter float-md-end pt-3 pe-2">
                    <?php echo $this->pagination->getPagesCounter(); ?>
                </p>
            <?php endif; ?>
            <div class="com-content-category-blog__pagination">
                <?php echo $this->pagination->getPagesLinks(); ?>
            </div>
        </div>
    <?php endif; ?>
</div>
