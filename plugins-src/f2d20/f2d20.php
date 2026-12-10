<?php
/**
 * plg_content_f2d20 — токены статей Fallout 2D20.
 *
 * Один плагин на всё, что в тексте выглядит как ссылка или подсказка:
 *
 *   {/CD}                      → иконка боевого кубика (/images/CD.png)
 *   {Боевой нож}               → ссылка на страницу каталога
 *   {10-мм пистолета}          → ссылка; падеж сохраняется как написан
 *   {Тихое}                    → «Тихое» с всплывающей подсказкой (качество/эффект)
 *   {weapon:boevoj-nozh|ножа}  → явная ссылка: id|текст (когда имя не находится)
 *   «Тихое» / “Тихое”          → подсказка, как раньше (кавычки = термин)
 *
 * Словари рядом с плагином:
 *   catalog-keys.json — предметы каталога: формы слов → ссылка
 *                       (tools/build_catalog_index.py; руками не правится)
 *   terms.json        — подсказки качеств/эффектов (tools/build_terms.py)
 *
 * Статьи не меняются: правка словаря или отключение плагина возвращает
 * исходный вид. Нераспознанный токен по умолчанию остаётся как написан
 * ({…} видно на странице — сразу заметно, что ссылка не настроена);
 * настройка «Неизвестный токен» умеет выводить его текстом или метить.
 *
 * CSS: .f2-tok (ссылка-токен), .dotted-tooltip/.tooltip-text (подсказка),
 * .cd-icon (кубик), .f2-miss (метка ненайденного токена в режиме отладки).
 */
defined('_JEXEC') or die;

use Joomla\CMS\Factory;
use Joomla\CMS\Plugin\CMSPlugin;

class PlgContentF2d20 extends CMSPlugin
{
    /** @var array|null предметы: id => ['n' => имя, 'u' => адрес, 't' => тип] */
    private $items = null;

    /** @var array|null формы слов: нормализованная форма => id */
    private $keys = null;

    /** @var array|null подсказки: нормализованный термин => [канонический вид, текст] */
    private $terms = null;

    /** @var string HTML иконки боевого кубика */
    private $cd = '<img src="/images/CD.png" class="cd-icon" alt="Боевой кубик">';

    /** @var int глубина вложенности <a> — внутри готовой ссылки не вмешиваемся */
    private $inLink = 0;

    /** @var int внутри <script>/<style>/<code>/<pre> — не трогаем */
    private $skip = 0;

    /** @var array токены, которые не нашлись (для отладки) */
    private $misses = array();

    /* ------------------------------------------------------------ словари --- */

    private function loadDictionaries()
    {
        if ($this->keys !== null) {
            return;
        }
        $this->keys  = array();
        $this->items = array();
        $this->terms = array();

        $file = __DIR__ . '/catalog-keys.json';
        $data = is_file($file) ? json_decode((string) file_get_contents($file), true) : null;
        if (is_array($data)) {
            $this->keys  = isset($data['keys']) && is_array($data['keys']) ? $data['keys'] : array();
            $this->items = isset($data['items']) && is_array($data['items']) ? $data['items'] : array();
        }

        $file = __DIR__ . '/terms.json';
        $data = is_file($file) ? json_decode((string) file_get_contents($file), true) : null;
        if (is_array($data)) {
            if (!empty($data['cd'])) {
                $this->cd = $data['cd'];
            }
            foreach (($data['terms'] ?? array()) as $title => $tip) {
                $this->terms[self::norm($title)] = array($title, $tip);
            }
        }
    }

    /**
     * Нормализация ключа. ОДНА И ТА ЖЕ логика в трёх местах:
     * build_catalog_index.py (norm), assets/token-studio.js (F2.norm), здесь.
     * Меняешь — меняй везде: тест tools/test_catalog_index.py.
     */
    public static function norm($s)
    {
        $s = (string) $s;
        $s = str_replace(array('Ё', 'ё'), 'е', $s);
        $s = function_exists('mb_strtolower') ? mb_strtolower($s, 'UTF-8') : strtolower($s);
        $s = str_replace(array('–', '—', '−', '‑'), '-', $s);
        $s = str_replace(array('«', '»', '„', '“', '”', '"', "'", '`', '{', '}'), '', $s);
        $s = str_replace("\xC2\xA0", ' ', $s);
        $s = preg_replace('/\s+/u', ' ', $s);
        $s = trim((string) $s);
        return preg_replace('/^[\s.,;:!?\-]+|[\s.,;:!?\-]+$/u', '', $s);
    }

    /* ------------------------------------------------------------ настройки --- */

    private function opt($name, $default)
    {
        if (isset($this->params) && is_object($this->params) && method_exists($this->params, 'get')) {
            $val = $this->params->get($name, $default);
            return ($val === null || $val === '') ? $default : $val;
        }
        return $default;
    }

    /* -------------------------------------------------------------- событие --- */

    public function onContentPrepare($context, &$article, &$params, $page = 0)
    {
        if (empty($article->text) || !is_string($article->text)) {
            return true;
        }
        // в админке и в формах редактирования текст не трогаем
        if (strpos($context, '.form') !== false || strpos($context, '.edit') !== false) {
            return true;
        }
        if (class_exists('Joomla\\CMS\\Factory')
            && Factory::getApplication()->isClient('administrator')) {
            return true;
        }
        // повторный проход (тот же материал в модуле/списке) — уже обработано
        if (!empty($article->f2d20_done)) {
            return true;
        }
        if (strpos($article->text, '{') === false && strpos($article->text, '«') === false
            && strpos($article->text, '“') === false
            && strpos($article->text, '&laquo;') === false
            && strpos($article->text, '&quot;') === false) {
            return true;
        }

        $this->loadDictionaries();
        $this->inLink = 0;
        $this->skip   = 0;
        $this->misses = array();

        $text = preg_replace_callback(
            '~(<[^>]*>)|(\{[^{}]{1,80}\})|(«[^«»]{1,80}»)|(“[^“”]{1,80}”)'
            . '|(&laquo;[^&]{1,80}&raquo;)|(&quot;[^&]{1,80}&quot;)~u',
            array($this, 'replace'),
            $article->text
        );
        if ($text !== null) {
            $article->text = $text;
        }
        $article->f2d20_done = 1;

        return true;
    }

    /* ------------------------------------------------------------ обработка --- */

    private function replace($m)
    {
        // тег: следим за <a> и за блоками, где текст трогать нельзя
        if (isset($m[1]) && $m[1] !== '') {
            $tag = strtolower($m[1]);
            if (preg_match('~^<\s*(script|style|code|pre)\b~', $tag)) {
                $this->skip++;
            } elseif (preg_match('~^</\s*(script|style|code|pre)\s*>~', $tag)) {
                $this->skip = max(0, $this->skip - 1);
            } elseif (preg_match('~^<\s*a\b~', $tag)) {
                $this->inLink++;
            } elseif (preg_match('~^</\s*a\s*>~', $tag)) {
                $this->inLink = max(0, $this->inLink - 1);
            }
            return $m[1];
        }

        if ($this->skip > 0 || $this->inLink > 0) {
            return $m[0];
        }

        $brace = isset($m[2]) && $m[2] !== '';
        $raw   = $brace ? $m[2] : $m[0];
        $inner = $brace ? mb_substr_poly($raw, 1, -1) : self::unquote($raw);
        $inner = trim($inner);
        if ($inner === '') {
            return $raw;
        }

        // {/CD} — иконка кубика
        if (strtoupper($inner) === '/CD') {
            return $this->cd;
        }

        // явный токен: {weapon:boevoj-nozh|ножа} / {item:weapon:boevoj-nozh}
        if ($brace && preg_match('~^([a-z_]+):(.+)$~u', $inner, $mm)) {
            $prefix = $mm[1];
            $rest   = $mm[2];
            $parts  = explode('|', $rest, 2);
            $ident  = ($prefix === 'item') ? $parts[0] : $prefix . ':' . $parts[0];
            $item   = isset($this->items[$ident]) ? $this->items[$ident] : null;
            $text   = isset($parts[1]) && trim($parts[1]) !== '' ? trim($parts[1])
                : ($item !== null && isset($item['n']) ? $item['n'] : $inner);
            if ($item !== null) {
                return $this->renderItem($item, $ident, $text);
            }
            if ($prefix !== 'item') {
                return $this->unknown($inner, $raw, $brace);
            }
        }

        $key = self::norm($inner);

        // предмет каталога
        if ($brace && isset($this->keys[$key])) {
            $ident = $this->keys[$key];
            if (isset($this->items[$ident])) {
                return $this->renderItem($this->items[$ident], $ident, $inner);
            }
        }

        // подсказка (качество/эффект) — и в {} и в «»
        if (!isset($this->terms[$key]) && $brace) {
            // «Отдача X», «Пожиратель патронов 2» — рейтинг в конце не мешает
            $trimmed = preg_replace('/\s*(?:x|\d+)$/u', '', $key);
            if ($trimmed !== '' && $trimmed !== $key && isset($this->terms[$trimmed])) {
                $key = $trimmed;
            }
        }
        if (isset($this->terms[$key])) {
            list($title, $tip) = $this->terms[$key];
            return '<span class="dotted-tooltip">«' . $this->esc($title) . '»'
                . '<span class="tooltip-text">' . $this->esc($tip) . '</span></span>';
        }

        if (!$brace) {
            // кавычки без термина — обычная цитата, не трогаем
            return $raw;
        }
        return $this->unknown($inner, $raw, $brace);
    }

    private function renderItem($item, $ident, $text)
    {
        $url = isset($item['u']) ? trim($item['u']) : '';
        if ($url === '' || $this->opt('links', '1') === '0') {
            // страницы пока нет: токен узнан, но ссылкой не становится
            return $this->esc_keep($text);
        }
        $attrs = '';
        $target = $this->opt('target', '');
        if ($target !== '') {
            $attrs .= ' target="' . $this->esc($target) . '" rel="noopener"';
        }
        if ($this->opt('debug', '0') === '1') {
            $attrs .= ' data-f2="' . $this->esc($ident) . '"';
        }
        $class = $this->opt('class', 'f2-tok');
        return '<a class="' . $this->esc($class) . '" href="' . $this->esc($url) . '"'
            . $attrs . '>' . $this->esc_keep($text) . '</a>';
    }

    private function unknown($inner, $raw, $brace)
    {
        $mode = (string) $this->opt('unknown', 'keep');
        if ($mode === 'keep') {
            return $raw;
        }
        $this->misses[] = $inner;
        if ($mode === 'mark') {
            return '<span class="f2-miss" title="токен не найден: '
                . $this->esc($inner) . '">' . $this->esc_keep($inner) . '</span>';
        }
        return $this->esc_keep($inner);
    }

    /* ------------------------------------------------------------- утилиты --- */

    /** Снять кавычки (в том числе HTML-сущности &laquo;/&quot;). */
    private static function unquote($s)
    {
        $s = (string) $s;
        $quotes = array('&laquo;', '&raquo;', '&quot;', '&bdquo;', '&ldquo;', '&rdquo;',
                        '«', '»', '„', '“', '”', '"');
        foreach ($quotes as $q) {
            if (strpos($s, $q) === 0) {
                $s = substr($s, strlen($q));
                break;
            }
        }
        foreach ($quotes as $q) {
            if ($q !== '' && substr($s, -strlen($q)) === $q) {
                $s = substr($s, 0, -strlen($q));
                break;
            }
        }
        return $s;
    }

    private function esc($s)
    {
        return htmlspecialchars((string) $s, ENT_QUOTES, 'UTF-8');
    }

    /**
     * Текст токена выводим как написан: он пришёл из HTML статьи, поэтому
     * тегов в нём быть не может (регулярка их не пускает), а сущности
     * (&nbsp;, &laquo;) должны остаться сущностями.
     */
    private function esc_keep($s)
    {
        return str_replace(array('<', '>'), array('&lt;', '&gt;'), (string) $s);
    }
}

if (!function_exists('mb_substr_poly')) {
    /**
     * Срез строки без mbstring (на сайте mbstring есть; нужен для тестов
     * и для редких сборок PHP без расширения).
     */
    function mb_substr_poly($s, $start, $length = null)
    {
        if (function_exists('mb_substr')) {
            return $length === null ? mb_substr($s, $start, null, 'UTF-8')
                : mb_substr($s, $start, $length, 'UTF-8');
        }
        $chars = preg_split('//u', (string) $s, -1, PREG_SPLIT_NO_EMPTY);
        $sliced = $length === null ? array_slice($chars, $start)
            : array_slice($chars, $start, $length);
        return implode('', $sliced);
    }
}
