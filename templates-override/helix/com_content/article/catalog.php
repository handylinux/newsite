<?php
/**
 * catalog.php — альтернативный макет материала «Каталог» для Helix Ultimate.
 *
 * Положить в: templates/shaper_helixultimate/html/com_content/article/catalog.php
 * (рядом с default.php; файл catalog.xml кладётся туда же).
 *
 * После этого в каждом материале (Материалы → материал → вкладка «Опции»)
 * появляется поле «Альтернативный макет» → «Каталог» и два переключателя:
 *   - «Наш заголовок (в контенте)»  (show_own_title, по умолчанию вкл)
 *   - «Кнопка „Назад в категорию“»  (show_back_category, по умолчанию вкл)
 *
 * Что делает макет:
 *   1. Кнопка «Назад в категорию: {категория}» НАД заголовком — в том же
 *      стиле, что кнопки «Вперед/Назад» внизу страницы (btn btn-sm btn-secondary).
 *   2. show_own_title=1: Joomla-заголовок (article-header) НЕ выводится —
 *      заголовок рисует наша вёрстка каталога (.page-title в контенте).
 *      show_own_title=0: контентный .page-title вырезается из вывода —
 *      показывается Joomla-заголовок. Оба варианта — полное скрытие,
 *      без display:none.
 *   3. Дублирующая ссылка на категорию из info-строки убирается
 *      (кнопка выше её заменяет); «Просмотры» не трогаются —
 *      управляются штатной опцией «Просмотры».
 *
 * ВАЖНО: default.php не заменяется и не правится — макет его запускает
 * и правит готовый вывод. Обновление Helix Ultimate ничего не сломает.
 */

defined('_JEXEC') or die;

use Joomla\CMS\Router\Route;
use Joomla\Component\Content\Site\Helper\RouteHelper;

$showOwnTitle   = (int) $this->item->params->get('show_own_title', 1);
$showBackLink   = (int) $this->item->params->get('show_back_category', 1);

ob_start();
include __DIR__ . '/default.php';
$html = ob_get_clean();

// 1/2. лишний заголовок вырезаем из вывода (полное скрытие)
if ($showOwnTitle) {
    // Joomla-заголовок материала не нужен — заголовок в контенте (.page-title)
    $html = preg_replace('#<div class="article-header">.*?</div>\s*#s', '', $html, 1);
} else {
    // контентный заголовок не нужен — вырезаем из тела
    $html = preg_replace('#<h2 class="page-title">.*?</h2>\s*#s', '', $html, 1);
}

// 3. дублирующая ссылка на категорию в info-строке не нужна
$html = preg_replace('#<span class="category-name"[^>]*>.*?</span>\s*#s', '', $html, 1);

// 4. кнопка «Назад в категорию» — теми же классами, что «Вперед/Назад»
if ($showBackLink && !empty($this->item->catid)) {
    $catUrl  = Route::_((new RouteHelper())->getCategoryRoute((int) $this->item->catid));
    $catName = htmlspecialchars((string) ($this->item->category_title ?? ''), ENT_QUOTES, 'UTF-8');
    $btn     = '<nav class="pagenavigation back-to-category" aria-label="Категория">'
             . '<span class="pagination ms-0">'
             . '<a class="btn btn-sm btn-secondary previous" href="' . $catUrl . '">'
             . '<span class="icon-chevron-left" aria-hidden="true"></span>'
             . '<span aria-hidden="true">Назад в категорию: ' . $catName . '</span>'
             . '</a></span></nav>' . "\n";

    if (strpos($html, '<div class="article-info') !== false) {
        // сразу над info-строкой (которая выше тела с нашим заголовком)
        $html = preg_replace('#<div class="article-info#', $btn . '<div class="article-info', $html, 1);
    } else {
        // фолбэк: прямо перед телом материала
        $html = preg_replace('#(<div class="com-content-article__body)#', $btn . '$1', $html, 1);
    }
}

echo $html;
