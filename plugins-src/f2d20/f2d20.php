<?php
/**
 * plg_content_f2d20 — токены статей Fallout 2D20.
 *
 * Зачем: на старом сайте это делал ReReplacer (63 правила). На новом сайте сторонний
 * плагин не нужен — хватает одной замены на выводе:
 *
 *   {/CD}            → иконка боевого кубика (/images/CD.png)
 *   {Тихое}          → «Тихое» с всплывающей подсказкой
 *   «Тихое» / “Тихое” → то же самое
 *
 * Словарь подсказок — terms.json рядом с плагином (собирается tools/build_terms.py
 * из правил ReReplacer старого сайта). Статьи при этом не меняются: правка словаря
 * или отключение плагина возвращает исходный вид.
 *
 * CSS подсказок уже есть в шаблоне: .dotted-tooltip / .tooltip-text.
 */
defined('_JEXEC') or die;

use Joomla\CMS\Factory;
use Joomla\CMS\Plugin\CMSPlugin;

class PlgContentF2d20 extends CMSPlugin
{
    /** @var array<string, array{0:string,1:string}> нижний регистр → [канонический вид, подсказка] */
    private $map = [];

    private $cd = '<img src="/images/CD.png" class="cd-icon" alt="Боевой кубик">';

    private function loadTerms(): void
    {
        if ($this->map) {
            return;
        }
        $file = __DIR__ . '/terms.json';
        $data = is_file($file) ? json_decode((string) file_get_contents($file), true) : null;
        if (is_array($data)) {
            if (!empty($data['cd'])) {
                $this->cd = $data['cd'];
            }
            foreach (($data['terms'] ?? []) as $title => $tip) {
                $this->map[mb_strtolower($title, 'UTF-8')] = [$title, $tip];
            }
        }
    }

    public function onContentPrepare($context, &$article, &$params, $page = 0)
    {
        if (empty($article->text) || !is_string($article->text)) {
            return true;
        }
        // в админке и в формах редактирования текст не трогаем
        if (strpos($context, '.form') !== false || strpos($context, '.edit') !== false) {
            return true;
        }
        if (Factory::getApplication()->isClient('administrator')) {
            return true;
        }
        if (strpos($article->text, '{') === false && strpos($article->text, '«') === false
            && strpos($article->text, '“') === false) {
            return true;
        }

        $this->loadTerms();
        $article->text = preg_replace_callback(
            '/\{([^{}]{1,40})\}|«([^«»]{1,40})»|“([^“”]{1,40})”/u',
            [$this, 'replaceToken'],
            $article->text
        );

        return true;
    }

    private function replaceToken(array $m): string
    {
        $raw   = $m[0];
        $inner = '';
        foreach ([1, 2, 3] as $i) {
            if (isset($m[$i]) && trim($m[$i]) !== '') {
                $inner = $m[$i];
                break;
            }
        }
        $inner = trim($inner);
        if ($inner === '') {
            return $raw;
        }
        if ($inner === '/CD') {
            return $this->cd;
        }

        $key = mb_strtolower(str_replace('ё', 'е', $inner), 'UTF-8');
        if (!isset($this->map[$key])) {
            // «Отдача X», «Пожиратель патронов 2» — рейтинг в конце не мешает
            $trimmed = preg_replace('/\s*(?:X|\d+)$/u', '', $key);
            if ($trimmed === '' || !isset($this->map[$trimmed])) {
                return $raw;   // неизвестный токен оставляем как есть (ссылки — следующий этап)
            }
            $key = $trimmed;
        }

        [$title, $tip] = $this->map[$key];

        return '<span class="dotted-tooltip">«' . $title . '»'
            . '<span class="tooltip-text">' . htmlspecialchars($tip, ENT_QUOTES, 'UTF-8') . '</span></span>';
    }
}
