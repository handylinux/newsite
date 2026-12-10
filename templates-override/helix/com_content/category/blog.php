<?php
/**
 * Диспетчер «Блога категории» (com_content/category).
 * Joomla 5 · Helix Ultimate.
 *
 * Путь: templates/shaper_helixultimate/html/com_content/category/blog.php
 * (это заглушка Helix — её содержимое заменяется этим кодом, файл не удалять).
 *
 * Механика:
 *   • в пункте меню «Блог категории» → вкладка «Показ страницы» →
 *     поле «Класс страницы»: написать  vitrina  → статьи выводятся витриной
 *     карточек (blog_showcase.php из этой же папки);
 *   • категория с маркером  perks-page  в поле «Метки метаданных»
 *     (категория → «Изменить категорию» → вкладка «Публикация») выводится
 *     карточками перков (blog_perks.php из этой же папки) — независимо от
 *     пункта меню: работает и по прямой ссылке, и через любой пункт;
 *   • маркер  origins-page  → витрина происхождений (blog_origins.php).
 *   • ни vitrina, ни маркера → нативный вывод ядра Joomla, без единого
 *     изменения (все обычные блоги сайта работают как работали).
 *
 * Опционально в «Класс страницы» можно задать папку картинок витрины:
 *   vitrina folder-bronya   → картинки берутся из images/bronya/<алиас>.png
 *   vitrina (без folder-*)  → по умолчанию images/weapons/<алиас>.png
 *
 * Откат: очистить содержимое этого файла (вернуть заглушку Helix) и удалить
 * blog_showcase.php / blog_perks.php — сайт мгновенно в стоковом виде.
 */

defined('_JEXEC') or die;

$sfx = (string) $this->params->get('pageclass_sfx', '');

// Кнопка «Назад в категорию: {родитель}» — для дочерних категорий, которых нет в меню
// (Стрелковое оружие → Оружие, Рейдеры → Бестиарий …). У категорий верхнего уровня
// родитель — корень, кнопка не выводится. См. _back_to_parent.php.
require_once __DIR__ . '/../_back_to_parent.php';
$backLang = (($this->category->language ?? '*') === '*') ? '' : (string) $this->category->language;
echo helix_back_to_parent_html((int) ($this->category->id ?? 0), $backLang);

if (preg_match('/(^|\s)vitrina(\s|$)/i', $sfx)) {
    require __DIR__ . '/blog_showcase.php';
    return;
}

// Перки: маркер в метаключевых словах категории (не зависит от меню).
// Файл витрины не залит → не роняем страницу, а отдаём штатный блог.
if (str_contains((string) ($this->category->metakey ?? ''), 'perks-page')
    && is_file(__DIR__ . '/blog_perks.php')) {
    require __DIR__ . '/blog_perks.php';
    return;
}

// Происхождения: тот же механизм — маркер origins-page в метаключевых
// категории; витрина карточек «иллюстрация на жёлтой панели + описание
// с тенью + кнопка Подробнее» (blog_origins.php из этой же папки).
if (str_contains((string) ($this->category->metakey ?? ''), 'origins-page')
    && is_file(__DIR__ . '/blog_origins.php')) {
    require __DIR__ . '/blog_origins.php';
    return;
}

// Без «vitrina» — нативный вывод ядра Joomla, без изменений.
require JPATH_ROOT . '/components/com_content/tmpl/category/blog.php';
