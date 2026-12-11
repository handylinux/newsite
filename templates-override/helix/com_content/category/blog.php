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
 *     vitrina     — витрина карточек (blog_showcase.php), 3 столбца
 *     vitrina-2   — витрина, 2 столбца
 *     vitrina-3   — витрина, 3 столбца
 *     vitrina-4   — витрина, 4 столбца
 *     (число в суффиксе = число столбцов на широком экране; слово остаётся
 *      CSS-классом обёртки, правила — в custom.css, блок «vitrina-cols.css»)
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
 * ЧИСЛО МАТЕРИАЛОВ: если пункт меню не задал num_intro_articles больше 10
 * (то есть настроек «по 12/24 на страницу» нет), витрина показывает ВСЕ
 * опубликованные материалы категории по алфавиту — пагинация при этом
 * подавляется, потому что делить уже нечего.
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

if (!function_exists('helix_vitrina_norm_word')) {
    /** Слово-маркер к единому виду: нижний регистр, разделители «+» и «_» → «-». */
    function helix_vitrina_norm_word(string $word): string
    {
        return str_replace(['+', '_'], '-', mb_strtolower(trim($word)));
    }
}

if (!function_exists('helix_vitrina_is_imgfulltext')) {
    /** Маркер карточки «картинка + текст статьи», суффикс — число столбцов. */
    function helix_vitrina_is_imgfulltext(string $word): bool
    {
        return (bool) preg_match('/^img-fulltext(-\d+)?$/', helix_vitrina_norm_word($word));
    }
}

if (!function_exists('helix_vitrina_has_marker')) {
    /** Есть ли среди слов маркер вида страницы. */
    function helix_vitrina_has_marker(array $words): bool
    {
        foreach ($words as $word) {
            if (in_array($word, ['perks-page', 'origins-page'], true)
                || preg_match('/^vitrina(-\d+)?$/', $word)
                || helix_vitrina_is_imgfulltext($word)) {
                return true;
            }
        }

        return false;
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

// Наследование: идём вверх по дереву всегда, но правила берём по-разному.
//   • служебные слова (folder-…) наследуются всегда — «родитель задаёт правила,
//     если ребёнок не задал свои»;
//   • маркер макета (vitrina / vitrina-N / perks-page / origins-page) — только
//     если у самой категории своего маркера нет;
//   • `plain` по пути останавливает поиск.
if (!$tagPlain && $catId > 0) {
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

    $inheritService = false;   // folder-* и т. п.
    $inheritMarker  = false;   // маркер макета, если своего нет
    $ancestorWords  = [];

    foreach ((array) $db->loadObjectList() as $ancestor) {
        $words = helix_vitrina_category_tags((int) $ancestor->id);
        if (in_array('plain', $words, true)) {
            break;                                  // plain останавливает поиск
        }
        $hasMarker = helix_vitrina_has_marker($words);
        foreach ($words as $w) {
            if ($w === 'plain') {
                continue;
            }
            $isMarker = (bool) preg_match('/^(vitrina(-\d+)?|perks-page|origins-page)$/', $w)
                || helix_vitrina_is_imgfulltext($w);
            if ($isMarker) {
                if (!$tagLayout) {                  // свой маркер главнее
                    $ancestorWords[] = $w;
                    $inheritMarker   = true;
                }
            } else {
                $ancestorWords[] = $w;              // служебные — всегда
                $inheritService  = true;
            }
        }
        if ($hasMarker && $tagLayout) {
            // у ребёнка свой маркер: маркеры предка дальше не ищем, службу — да
            continue;
        }
    }

    if ($inheritService || $inheritMarker) {
        $tagWords = array_values(array_unique(array_merge($tagWords, $ancestorWords)));
    }
}

// `plain` отменяет витрину у самой категории (все варианты vitrina-N тоже).
if ($tagPlain) {
    $tagWords = array_values(array_filter(
        $tagWords,
        static fn (string $w): bool => !preg_match('/^vitrina(-\d+)?$/', $w)
            && !helix_vitrina_is_imgfulltext($w)
    ));
}

// --- 3. объединённый набор слов ------------------------------------------
$sfx = trim(preg_replace(
    '/\s+/u',
    ' ',
    implode(' ', array_unique(array_filter(preg_split('/\s+/u', implode(' ', [
        $menuSfx,
        implode(' ', $tagWords),
        implode(' ', $metaWords),
        $paramSfx,
    ])) ?: [])))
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
    if (helix_vitrina_is_imgfulltext($word)) {
        // маркер карточки с текстом: сам по себе классом не становится,
        // но задаёт число столбцов той же сеткой, что и витрина
        if (preg_match('/-(\d+)$/', helix_vitrina_norm_word($word), $mm)) {
            $classes[] = 'vitrina-' . $mm[1];
        } elseif (!in_array('vitrina', $classes, true)) {
            $classes[] = 'vitrina';
        }
        continue;
    }
    $classes[] = $word;
}
$wrapClass = implode(' ', array_unique($classes));

// --- 6. выбор макета ------------------------------------------------------
$layout   = null;
$sfxWords = preg_split('/\s+/u', $sfx) ?: [];
$isVitrina = (bool) array_filter($sfxWords, static fn (string $w): bool =>
    (bool) preg_match('/^vitrina(-\d+)?$/', $w) || helix_vitrina_is_imgfulltext($w));
if ($isVitrina && is_file(__DIR__ . '/blog_showcase.php')) {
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
            // Выборка подменена целиком: штатная пагинация ядра уже ничего не
            // делит, но её блок остаётся и врёт («Страница 1 из 3» при всех
            // карточках на одной странице). Макет его не выводит.
            $f2d20ShowAll = true;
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
    // $f2d20ShowAll выставляет ветка выше, если показаны все материалы
    require __DIR__ . '/' . $layout;
} else {
    require JPATH_ROOT . '/components/com_content/tmpl/category/blog.php';
}
if ($wrapClass !== '') {
    echo '</div>';
}
