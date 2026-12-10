<?php
/**
 * Тест плагина токенов plg_content_f2d20 — без Joomla и без сервера.
 *
 * Сам по себе это обычный CLI-скрипт: php tools/test_f2d20.php
 * Если PHP в системе нет, тот же тест гоняется через php-wasm:
 *   npm i --no-save php-wasm && node tools/run_php_test.js
 *
 * Проверяем то, что нельзя проверить питоном: регулярку по живой статье,
 * поведение внутри <a>/<code>, идемпотентность (плагин вызывается дважды —
 * на article и на модули) и настройки.
 */

namespace {
    define('_JEXEC', 1);

    // php-wasm идёт без mbstring — минимальный полифилл на время теста
    if (!function_exists('mb_strlen')) {
        function _t_chars($s) { return preg_split('//u', $s, -1, PREG_SPLIT_NO_EMPTY); }
        function mb_strlen($s, $enc = null) { return count(_t_chars($s)); }
        function mb_substr($s, $start, $len = null, $enc = null) {
            $c = _t_chars($s);
            return implode('', $len === null ? array_slice($c, $start) : array_slice($c, $start, $len));
        }
        function mb_strtolower($s, $enc = null) {
            $up = _t_chars('АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ');
            $lo = _t_chars('абвгдеёжзийклмнопрстуфхцчшщъыьэюя');
            $map = array();
            foreach ($up as $i => $ch) { $map[$ch] = $lo[$i]; }
            return strtr($s, $map);
        }
    }
}

namespace Joomla\CMS {
    class App
    {
        public $admin = false;
        public function isClient($client) { return (bool) $this->admin; }
    }
    class Factory
    {
        public static $app;
        public static function getApplication()
        {
            if (!self::$app) { self::$app = new App(); }
            return self::$app;
        }
    }
}

namespace Joomla\CMS\Plugin {
    class Params
    {
        private $data;
        public function __construct($data = array()) { $this->data = $data; }
        public function get($key, $default = null)
        {
            return array_key_exists($key, $this->data) ? $this->data[$key] : $default;
        }
    }
    class CMSPlugin
    {
        public $params;
        public function __construct($params = null) { $this->params = $params ?: new Params(); }
    }
}

namespace {
    $root = dirname(__DIR__);
    require $root . '/plugins-src/f2d20/f2d20.php';

    $fails = 0;
    $pass  = 0;

    function render($html, $opts = array(), $times = 1)
    {
        $plugin  = new \PlgContentF2d20(new \Joomla\CMS\Plugin\Params($opts));
        $article = new \stdClass();
        $article->text = $html;
        $params = new \stdClass();
        for ($i = 0; $i < $times; $i++) {
            $plugin->onContentPrepare('com_content.article', $article, $params, $i);
        }
        return $article->text;
    }

    function check($name, $html, $opts, $test)
    {
        global $fails, $pass;
        $out = render($html, $opts);
        $ok  = $test($out);
        if ($ok) {
            $pass++;
            echo "ok   $name\n";
        } else {
            $fails++;
            echo "FAIL $name\n  got:  $out\n";
        }
        return $out;
    }

    function has($needle) { return function ($out) use ($needle) { return strpos($out, $needle) !== false; }; }
    function hasnt($needle) { return function ($out) use ($needle) { return strpos($out, $needle) === false; }; }

    // --- ссылки: падеж сохраняется, текст не меняется
    check('ссылка/боевой нож', '<p>Возьмите {боевой нож}.</p>', array(),
        has('<a class="f2-tok" href="/oruzhie/oruzhie-blizhnego-boya/boevoj-nozh">боевой нож</a>'));

    check('ссылка/падеж', '<p>Урон от {10-мм пистолета}.</p>', array(),
        has('href="/oruzhie/strelkovoe-oruzhie/10-mm-pistolet">10-мм пистолета</a>'));

    check('ссылка/регистр как написан', '<p>{Боевой Нож}</p>', array(),
        has('>Боевой Нож</a>'));

    // --- подсказки качеств и эффектов
    check('подсказка/фигурные скобки', '<p>Качество {Тихое}.</p>', array(),
        function ($out) { return substr_count($out, 'class="dotted-tooltip"') === 1; });

    check('подсказка/кавычки', '<p>Качество «Тихое» и “Тихое”.</p>', array(),
        function ($out) { return substr_count($out, 'class="dotted-tooltip"') === 2; });

    check('подсказка/сущности', '<p>&laquo;Тихое&raquo; и &quot;Тихое&quot;.</p>', array(),
        function ($out) { return substr_count($out, 'class="dotted-tooltip"') === 2; });

    check('подсказка/простая цитата не трогается', '<p>«просто цитата»</p>', array(),
        hasnt('dotted-tooltip'));

    // --- кубик
    check('кубик', '<p>Урон 6 {/CD}.</p>', array(),
        has('src="/images/CD.png"'));

    // --- нет страницы: токен узнан, но ссылки нет
    check('ждёт страницы', '<p>{Рюкзак (малый)}</p>', array(),
        function ($out) { return strpos($out, '<a ') === false && strpos($out, '{') === false; });

    // --- явный токен: текст свой, цель по id
    check('явный токен', '<p>{weapon:boevoj-nozh|ножа}</p>', array(),
        has('href="/oruzhie/oruzhie-blizhnego-boya/boevoj-nozh">ножа</a>'));

    // --- не вмешиваемся в ссылки и код
    check('внутри ссылки', '<p><a href="/x">{боевой нож}</a></p>', array(),
        function ($out) { return substr_count($out, '<a ') === 1; });

    check('внутри code', '<p><code>{боевой нож}</code></p>', array(),
        hasnt('f2-tok'));

    // --- настройка «неизвестный токен»
    check('неизвестный/по умолчанию как написано', '<p>{абракадабра}</p>', array(),
        has('{абракадабра}'));

    check('неизвестный/текстом', '<p>{абракадабра}</p>', array('unknown' => 'text'),
        function ($out) { return strpos($out, 'абракадабра') !== false && strpos($out, '{') === false; });

    check('неизвестный/метка', '<p>{абракадабра}</p>', array('unknown' => 'mark'),
        has('class="f2-miss"'));

    // --- выключатели
    check('ссылки выключены', '<p>{боевой нож} и {Тихое}</p>', array('links' => '0'),
        function ($out) {
            return strpos($out, '<a ') === false
                && strpos($out, 'dotted-tooltip') !== false
                && strpos($out, 'боевой нож') !== false;
        });

    check('target и rel', '<p>{боевой нож}</p>', array('target' => '_blank'),
        function ($out) { return strpos($out, 'target="_blank"') !== false && strpos($out, 'rel="noopener"') !== false; });

    check('свой класс', '<p>{боевой нож}</p>', array('class' => 'my-link'),
        has('class="my-link"'));

    // --- идемпотентность: второй проход не должен вкладывать ссылки
    $twice = render('<p>{боевой нож}</p>', array(), 2);
    if (substr_count($twice, '<a ') === 1 && $pass >= 0) {
        $pass++;
        echo "ok   повторный вызов\n";
    } else {
        $fails++;
        echo "FAIL повторный вызов\n  got:  $twice\n";
    }

    // --- текст без токенов не меняется побайтно
    $plain = '<p>Просто текст с &laquo;кавычками&raquo; и <b>тегами</b>.</p>';
    if (render($plain) === $plain) {
        $pass++;
        echo "ok   текст без токенов\n";
    } else {
        $fails++;
        echo "FAIL текст без токенов\n  got:  " . render($plain) . "\n";
    }

    // --- словарь на месте и не гигантский
    $keys = $root . '/plugins-src/f2d20/catalog-keys.json';
    if (!is_file($keys)) {
        $fails++;
        echo "FAIL словарь: нет plugins-src/f2d20/catalog-keys.json\n";
    } else {
        $size = filesize($keys);
        $data = json_decode(file_get_contents($keys), true);
        if ($size < 1024 * 1024 && is_array($data) && !empty($data['keys'])) {
            $pass++;
            echo 'ok   словарь: ' . count($data['keys']) . " словоформ, " . round($size / 1024) . " КБ\n";
        } else {
            $fails++;
            echo "FAIL словарь: битый или больше 1 МБ\n";
        }
    }

    echo "\n";
    if ($fails) {
        echo "ПРОВАЛЕНО: $fails (пройдено $pass)\n";
        exit(1);
    }
    echo "всё в порядке ($pass)\n";
    exit(0);
}
