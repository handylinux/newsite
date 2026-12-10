<?php
/**
 * Диспетчер «Блога категории» (com_content/category).
 * Joomla 5 · Helix Ultimate.
 *
 * Путь: templates/shaper_helixultimate/html/com_content/category/blog.php
 * (это заглушка Helix — её содержимое заменяется этим кодом, файл не удалять).
 *
 * ВИД СТРАНИЦЫ ЗАДАЁТСЯ ТЕГОМ КАТЕГОРИИ (основной способ) — «Категория →
 * вкладка «Публикация» → поле «Теги»»:
 *
 *     vitrina     — витрина карточек (blog_showcase.php)
 *     plain       — «обычный блог»: витрина выключена и НЕ наследуется от родителя
 *     perks-page  — карточки перков (blog_perks.php)
 *     origins-page— витрина происхождений (blog_origins.php)
 *
 * НАСЛЕДОВАНИЕ: если у самой категории тега-маркера нет, ищем вверх по дереву
 * до первой категории с маркером. `plain` по пути останавливает поиск.
 * Так «Напитки» внутри «Снаряжения» становятся витриной без правки каждой
 * категории — достаточно одного тега на родителе.
 *
 * Дополнительно (значения складываются, меню — главнее):
 *   1. пункт меню → «Показ страницы» → «Класс страницы» — как было раньше;
 *   2. метки метаданных категории — folder-<имя> (папка картинок витрины),
 *      perks-page / origins-page (старый способ, поддерживается);
 *   3. параметры категории (`jos_categories.params`) → ключ `pageclass_sfx`.
 *
 * Найденные слова выводятся обёрткой `<div class="…">` вокруг содержимого —
 * именно по этим классам написаны стили (.vitrina .v-grid, .vitrina .v-card),
 * поэтому витрина выглядит одинаково и с пунктом меню, и без него.
 * Маркеры `*-page`, `plain` и `folder-*` в CSS-классы не попадают.
 *
 * Заголовок страницы: если у пункта меню «Заголовок страницы» выключен, но в
 * параметрах категории `show_page_heading` включён — берём его (и `page_heading`).
 *
 * Ничего не совпало — нативный вывод ядра Joomla, без изменений.
 *
 * Откат: очистить содержимое этого файла (вернуть заглушку Helix) и удалить
 * blog_showcase.php / blog_perks.php / blog_origins.php.
 */

defined('_JEXEC') or die;

/** @var \Joomla\Component\Content\Site\View\Category\HtmlView $this */

use Joomla\CMS\Factory;
use Joomla\CMS\Helper\TagsHelper;
use Joomla\Registry\Registry;

if (!function_exists('helix_vitrina_category_tags')) {
    /**
     * Слова-маркеры одной категории: заголовки и алиасы её тегов в нижнем регистре.
     *
     * @return string[]
     */
    function helix_vitrina_category_tags(int $catid): array
    {
        if ($catid <= 0) {
            return [];
        }

        try {
            $helper = new TagsHelper();
            $tags   = $helper->getItemTags('com_content.category', $catid);
        } catch (\Throwable $e) {
            return [];
        }

        $words = [];
        foreach ((array) $tags as $tag) {
            foreach (['title', 'alias'] as $key) {
                $value = isset($tag->$key) ? trim(mb_strtolower((string) $tag->$key)) : '';
                if ($value !== '') {
                    $words[] = $value;
                }
            }
        }

        return array_values(array_unique($words));
    }
}

if (!function_exists('helix_vitrina_has_marker')) {
    /** Есть ли среди слов маркер вида страницы. */
    function helix_vitrina_has_marker(array $words): bool
    {
        return (bool) array_intersect($words, ['vitrina', 'perks-page', 'origins-page']);
    }
}

$catParams = ($this->category->params instanceof Registry) ? $this->category->params : new Registry();
$catId     = (int) ($this->category->id ?? 0);

// --- 1. слова из пункта меню, меток и параметров категории ----------------
$menuSfx   = (string) $this->params->get('pageclass_sfx', '');
$metaWords = preg_split('/[\s,]+/u', mb_strtolower((string) ($this->category->metakey ?? '')), -1, PREG_SPLIT_NO_EMPTY) ?: [];
$paramSfx  = (string) $catParams->get('pageclass_sfx', '');

// --- 2. слова из тегов категории + наследование от родителя ---------------
$tagWords   = helix_vitrina_category_tags($catId);
$tagLayout  = helix_vitrina_has_marker($tagWords);
$tagPlain   = in_array('plain', $tagWords, true);

if (!$tagLayout && !$tagPlain && $catId > 0) {
    // Ближайший предок с маркером; `plain` по пути останавливает поиск.
    $db    = Factory::getContainer()->get(\Joomla\Database\DatabaseInterface::class);
    $query = $db->getQuery(true)
        ->select($db->quoteName(['id', 'title', 'published']))
        ->from($db->quoteName('#__categories'))
        ->where($db->quoteName('extension') . ' = ' . $db->quote('com_content'))
        ->where($db->quoteName('lft') . ' < ' . (int) ($this->category->lft ?? 0))
        ->where($db->quoteName('rgt') . ' > ' . (int) ($this->category->rgt ?? 0))
        ->where($db->quoteName('published') . ' = 1')
        ->order($db->quoteName('lft') . ' DESC');
    $db->setQuery($query);

    foreach ((array) $db->loadObjectList() as $ancestor) {
        $ancestorWords = helix_vitrina_category_tags((int) $ancestor->id);
        if (in_array('plain', $ancestorWords, true)) {
            break;
        }
        if (helix_vitrina_has_marker($ancestorWords)) {
            // Наследуем маркер и служебные слова (папка картинок — тоже).
            $tagWords = array_values(array_unique(array_merge($tagWords, $ancestorWords)));
            break;
        }
    }
}

// `plain` отменяет витрину у самой категории.
if ($tagPlain) {
    $tagWords = array_values(array_diff($tagWords, ['vitrina']));
}

// --- 3. объединённый набор слов ------------------------------------------
$sfx = trim(preg_replace(
    '/\s+/u',
    ' ',
    implode(' ', array_filter([
        $menuSfx,
        implode(' ', $tagWords),
        implode(' ', $metaWords),
        $paramSfx,
    ]))
));

// --- 4. заголовок страницы из параметров категории ------------------------
if (!$this->params->get('show_page_heading') && $catParams->get('show_page_heading')) {
    $this->params->set('show_page_heading', 1);
    if ($catParams->get('page_heading')) {
        $this->params->set('page_heading', (string) $catParams->get('page_heading'));
    }
}

// --- 5. обёртка: только настоящие CSS-классы ------------------------------
$classes = [];
foreach (preg_split('/\s+/u', $sfx) as $word) {
    if ($word === '' || preg_match('/^(folder-|.*-page$|plain$)/i', $word)) {
        continue;                                   // служебные маркеры
    }
    $classes[] = $word;
}
$wrapClass = implode(' ', array_unique($classes));

// --- 6. выбор макета ------------------------------------------------------
$layout   = null;
$sfxWords = preg_split('/\s+/u', $sfx) ?: [];
if (in_array('vitrina', $sfxWords, true) && is_file(__DIR__ . '/blog_showcase.php')) {
    $layout = 'blog_showcase.php';
} elseif (in_array('perks-page', $sfxWords, true) && is_file(__DIR__ . '/blog_perks.php')) {
    $layout = 'blog_perks.php';
} elseif (in_array('origins-page', $sfxWords, true) && is_file(__DIR__ . '/blog_origins.php')) {
    $layout = 'blog_origins.php';
}

// Витрина без пункта меню: блоговых настроек у категории нет, и Joomla отдала
// бы 3–4 статьи по умолчанию (num_leading + num_intro + num_links). Для витрины
// это бессмысленно — показываем ВСЕ материалы категории.
// Если пункт меню задал num_intro_articles больше 10, ничего не трогаем:
// настройки пункта меню главнее (так живёт «Еда» с её 300).
if ($layout === 'blog_showcase.php'
    && (int) $this->params->get('num_intro_articles', 0) <= 10
    && $catId > 0) {
    try {
        $db2  = Factory::getContainer()->get(\Joomla\Database\DatabaseInterface::class);
        $user = Factory::getApplication()->getIdentity() ?: Factory::getApplication()->getSession()->get('user');
        $lvl  = Factory::getApplication()->getIdentity()->getAuthorisedViewLevels();
        $q    = $db2->getQuery(true)
            ->select($db2->quoteName(['a.id', 'a.title', 'a.alias', 'a.catid', 'a.language', 'a.introtext', 'a.images', 'a.attribs']))
            ->from($db2->quoteName('#__content', 'a'))
            ->where($db2->quoteName('a.state') . ' = 1')
            ->where($db2->quoteName('a.catid') . ' = ' . (int) $catId)
            ->whereIn($db2->quoteName('a.access'), array_map('intval', $lvl))
            ->where('(' . $db2->quoteName('a.publish_up') . ' IS NULL OR ' . $db2->quoteName('a.publish_up') . ' <= NOW())')
            ->where('(' . $db2->quoteName('a.publish_down') . ' IS NULL OR ' . $db2->quoteName('a.publish_down') . ' >= NOW())')
            ->order($db2->quoteName('a.title') . ' ASC');
        $db2->setQuery($q);

        $items = [];
        foreach ((array) $db2->loadObjectList() as $row) {
            $row->slug = $row->alias;               // витрина ждёт slug для маршрута
            $items[]   = $row;
        }
        if ($items) {
            $this->lead_items  = $items;
            $this->intro_items = [];
            $this->link_items  = [];
        }
    } catch (\Throwable $e) {
        // Ничего не делаем: останется штатная выборка ядра.
    }
}

// Витрине и карточкам нужен класс страницы из params (папка картинок и т. п.).
$this->params->set('pageclass_sfx', $sfx);

// --- 7. кнопка «Назад в категорию: {родитель}» ----------------------------
require_once __DIR__ . '/../_back_to_parent.php';
$backLang = (($this->category->language ?? '*') === '*') ? '' : (string) $this->category->language;
echo helix_back_to_parent_html($catId, $backLang);

// --- 8. вывод -------------------------------------------------------------
if ($wrapClass !== '') {
    echo '<div class="' . htmlspecialchars($wrapClass, ENT_QUOTES, 'UTF-8') . '">';
}
if ($layout !== null) {
    require __DIR__ . '/' . $layout;
} else {
    require JPATH_ROOT . '/components/com_content/tmpl/category/blog.php';
}
if ($wrapClass !== '') {
    echo '</div>';
}
