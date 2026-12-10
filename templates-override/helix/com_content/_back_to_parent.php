<?php

/**
 * _back_to_parent.php — кнопка «Назад в категорию: {родитель}» для страниц категорий.
 *
 * Зачем: дочерние категории (Оружие, Стрелковое оружие, Силовая броня, Рейдеры …)
 * открываются по прямым ссылкам и из витрин, но в главном меню их нет — без кнопки
 * со страницы некуда подняться выше. Кнопка ведёт в РОДИТЕЛЬСКУЮ категорию:
 *   /snaryazhenie/oruzhie            → «Назад в категорию: Снаряжение»
 *   /snaryazhenie/oruzhie/strelkovoe → «Назад в категорию: Оружие»
 *
 * У категорий верхнего уровня (Снаряжение, Бестиарий, Происхождения, Перки …)
 * родитель — корень, кнопка не выводится.
 *
 * Разметка и стили — те же, что у кнопки в статье (html/com_content/article/default.php):
 * nav.pagenavigation.back-to-category + btn btn-sm btn-secondary, CSS в custom.css
 * (блок .back-to-category, исходник — assets/back-to-category.css).
 *
 * Путь на сайте: templates/shaper_helixultimate/html/com_content/_back_to_parent.php
 */

defined('_JEXEC') or die;

if (!function_exists('helix_back_to_parent_html')) {
    /**
     * @param int    $catId  id категории, на странице которой мы находимся
     * @param string $lang   язык категории ('*' → текущий)
     */
    function helix_back_to_parent_html(int $catId, string $lang = ''): string
    {
        if ($catId <= 0) {
            return '';
        }

        try {
            $cat = \Joomla\CMS\Categories\Categories::getInstance('content')->get($catId);

            // Категория верхнего уровня — родитель корень, подниматься некуда.
            if (!$cat || (int) $cat->level < 2) {
                return '';
            }

            $parent = $cat->getParent();
            if (!$parent || (int) $parent->id <= 1) {
                return '';
            }

            $route = \Joomla\Component\Content\Site\Helper\RouteHelper::getCategoryRoute((int) $parent->id, $lang);
            $url   = \Joomla\CMS\Router\Route::_($route);
            $name  = htmlspecialchars((string) $parent->title, ENT_QUOTES, 'UTF-8');

            return '<nav class="pagenavigation back-to-category" aria-label="Категория">'
                . '<span class="pagination ms-0">'
                . '<a class="btn btn-sm btn-secondary previous" href="' . $url . '">'
                . '<span class="icon-chevron-left" aria-hidden="true"></span>'
                . '<span aria-hidden="true">Назад в категорию: ' . $name . '</span>'
                . '</a></span></nav>';
        } catch (\Throwable $e) {
            // Страница не должна падать из-за кнопки: текст ошибки — в HTML-комментарий.
            return '<!-- back-to-parent-error: ' . htmlspecialchars($e->getMessage(), ENT_QUOTES, 'UTF-8') . ' -->';
        }
    }
}
