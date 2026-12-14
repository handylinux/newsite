<?php

/**
 * Переопределение ядрового лэйаута Joomla: layouts/joomla/content/readmore.php
 * Шаблон: shaper_helixultimate · путь: html/layouts/joomla/content/readmore.php
 *
 * Что делает: рисует ссылку «Подробнее» (та, что появляется из <hr id="system-readmore">).
 * Обычный вид — штатная кнопка Joomla. Если у статьи кастомное поле
 * «Ссылка «Подробнее»» (readmore_style) = «кнопка CTA» — выводится наша кнопка
 * .wrapper > .cta с шевроном, та же, что в карточках витрины.
 */

defined('_JEXEC') or die;

use Joomla\CMS\Factory;
use Joomla\CMS\HTML\HTMLHelper;
use Joomla\CMS\Language\Text;

$params    = $displayData['params'];
$item      = $displayData['item'];
$direction = Factory::getLanguage()->isRtl() ? 'left' : 'right';
$link      = (string) ($displayData['link'] ?? '');

// --- вид ссылки: тег статьи CTA (или поле readmore_style = cta) ------------
$rmCta = false;
$norm  = static function (string $v): string {
    return strtolower(preg_replace('/[^a-zа-я0-9]+/iu', '', $v));
};
$ctaWords = ['cta', 'ctareadmore', 'readmorecta', 'кнопкаcta', 'ctaкнопка'];
foreach ((array) ($item->tags ?? []) as $tag) {
    $alias = (string) ($tag->alias ?? '');
    $title = (string) ($tag->title ?? '');
    if (in_array($norm($alias), $ctaWords, true) || in_array($norm($title), $ctaWords, true)) {
        $rmCta = true;
        break;
    }
}

// --- вид ссылки: читаем кастомное поле readmore_style ----------------------
$rmStyle = '';
if (!empty($item->jcfields)) {
    foreach ($item->jcfields as $field) {
        if (($field->name ?? '') === 'readmore_style') {
            $rmStyle = (string) ($field->rawvalue ?? $field->value ?? '');
            break;
        }
    }
}
if ($rmStyle === '' && !empty($item->id)) {
    try {
        $fields = \Joomla\Component\Fields\Administrator\Helper\FieldsHelper::getFields('com_content.article', $item, true);
        foreach ((array) $fields as $field) {
            if (($field->name ?? '') === 'readmore_style') {
                $rmStyle = (string) ($field->rawvalue ?? $field->value ?? '');
                break;
            }
        }
    } catch (\Throwable $e) {
        $rmStyle = '';
    }
}

// --- текст и подпись ссылки (как в ядре) ----------------------------------
if (!$params->get('access-view')) {
    $label = Text::_('JGLOBAL_REGISTER_TO_READ_MORE');
    $aria  = Text::_('JGLOBAL_REGISTER_TO_READ_MORE') . ' ' . $item->title;
} elseif ($readmore = $item->alternative_readmore) {
    $label = $readmore;
    if ($params->get('show_readmore_title', 0) != 0) {
        $label .= ' ' . HTMLHelper::_('string.truncate', $item->title, $params->get('readmore_limit'), true, false);
    }
    $aria = $readmore . ' ' . $item->title;
} elseif ($params->get('show_readmore_title', 0) == 0) {
    $label = Text::_('JGLOBAL_READ_MORE');
    $aria  = Text::sprintf('JGLOBAL_READ_MORE_TITLE', $item->title);
} else {
    $label = Text::sprintf('JGLOBAL_READ_MORE_TITLE', HTMLHelper::_('string.truncate', $item->title, $params->get('readmore_limit'), true, false));
    $aria  = $label;
}

// --- шеврон CTA: тот же SVG, что в карточках витрины -----------------------
$arrow = '<svg width="36px" height="23px" viewBox="0 0 66 43" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    . '<g stroke="none" stroke-width="1" fill="none" fill-rule="evenodd">'
    . '<path class="one" d="M40.1543933,3.89485454 L43.9763149,0.139296592 C44.1708311,-0.0518420739 44.4826329,-0.0518571125 44.6771675,0.139262789 L65.6916134,20.7848311 C66.0855801,21.1718824 66.0911863,21.8050225 65.704135,22.1989893 C65.7000188,22.2031791 65.6958657,22.2073326 65.6916762,22.2114492 L44.677098,42.8607841 C44.4825957,43.0519059 44.1708242,43.0519358 43.9762853,42.8608513 L40.1545186,39.1069479 C39.9575152,38.9134427 39.9546793,38.5968729 40.1481845,38.3998695 C40.1502893,38.3977268 40.1524132,38.395603 40.1545562,38.3934985 L56.9937789,21.8567812 C57.1908028,21.6632968 57.193672,21.3467273 57.0001876,21.1497035 C56.9980647,21.1475418 56.9959223,21.1453995 56.9937605,21.1432767 L40.1545208,4.60825197 C39.9574869,4.41477773 39.9546013,4.09820839 40.1480756,3.90117456 C40.1501626,3.89904911 40.1522686,3.89694235 40.1543933,3.89485454 Z" fill="#FFFFFF"></path>'
    . '<path class="two" d="M20.1543933,3.89485454 L23.9763149,0.139296592 C24.1708311,-0.0518420739 24.4826329,-0.0518571125 24.6771675,0.139262789 L45.6916134,20.7848311 C46.0855801,21.1718824 46.0911863,21.8050225 45.704135,22.1989893 C45.7000188,22.2031791 45.6958657,22.2073326 45.6916762,22.2114492 L24.677098,42.8607841 C24.4825957,43.0519059 24.1708242,43.0519358 23.9762853,42.8608513 L20.1545186,39.1069479 C19.9575152,38.9134427 19.9546793,38.5968729 20.1481845,38.3998695 C20.1502893,38.3977268 20.1524132,38.395603 20.1545562,38.3934985 L36.9937789,21.8567812 C37.1908028,21.6632968 37.193672,21.3467273 37.0001876,21.1497035 C36.9980647,21.1475418 36.9959223,21.1453995 36.9937605,21.1432767 L20.1545208,4.60825197 C19.9574869,4.41477773 19.9546013,4.09820839 20.1480756,3.90117456 C20.1501626,3.89904911 20.1522686,3.89694235 20.1543933,3.89485454 Z" fill="#FFFFFF"></path>'
    . '<path class="three" d="M0.154393339,3.89485454 L3.97631488,0.139296592 C4.17083111,-0.0518420739 4.48263286,-0.0518571125 4.67716753,0.139262789 L25.6916134,20.7848311 C26.0855801,21.1718824 26.0911863,21.8050225 25.704135,22.1989893 C25.7000188,22.2031791 25.6958657,22.2073326 25.6916762,22.2114492 L4.67709797,42.8607841 C4.48259567,43.0519059 4.17082418,43.0519358 3.97628526,42.8608513 L0.154518591,39.1069479 C-0.0424848215,38.9134427 -0.0453206733,38.5968729 0.148184538,38.3998695 C0.150289256,38.3977268 0.152413239,38.395603 0.154556228,38.3934985 L16.9937789,21.8567812 C17.1908028,21.6632968 17.193672,21.3467273 17.0001876,21.1497035 C16.9980647,21.1475418 16.9959223,21.1453995 16.9937605,21.1432767 L0.15452076,4.60825197 C-0.0425130651,4.41477773 -0.0453986756,4.09820839 0.148075568,3.90117456 C0.150162624,3.89904911 0.152268631,3.89694235 0.154393339,3.89485454 Z" fill="#FFFFFF"></path>'
    . '</g></svg>';
?>

<?php if ($rmCta || $rmStyle === 'cta') : ?>
    <div class="wrapper readmore readmore--cta">
        <a class="cta" href="<?php echo $link; ?>" aria-label="<?php echo $this->escape($aria); ?>">
            <span><?php echo $this->escape($label); ?></span>
            <span><?php echo $arrow; ?></span>
        </a>
    </div>
<?php else : ?>
    <p class="readmore">
        <?php if (!$params->get('access-view')) : ?>
            <a class="btn btn-secondary" href="<?php echo $link; ?>" aria-label="<?php echo $this->escape($aria); ?>">
                <?php echo '<span class="icon-chevron-' . $direction . '" aria-hidden="true"></span>'; ?>
                <?php echo $this->escape($label); ?>
            </a>
        <?php elseif ($item->alternative_readmore) : ?>
            <a class="btn btn-secondary" href="<?php echo $link; ?>" aria-label="<?php echo $this->escape($aria); ?>">
                <?php echo '<span class="icon-chevron-' . $direction . '" aria-hidden="true"></span>'; ?>
                <?php echo $this->escape($readmore); ?>
                <?php if ($params->get('show_readmore_title', 0) != 0) : ?>
                    <?php echo HTMLHelper::_('string.truncate', $item->title, $params->get('readmore_limit'), true, false); ?>
                <?php endif; ?>
            </a>
        <?php elseif ($params->get('show_readmore_title', 0) == 0) : ?>
            <a class="btn btn-secondary" href="<?php echo $link; ?>" aria-label="<?php echo $this->escape($aria); ?>">
                <?php echo '<span class="icon-chevron-' . $direction . '" aria-hidden="true"></span>'; ?>
                <?php echo Text::_('JGLOBAL_READ_MORE'); ?>
            </a>
        <?php else : ?>
            <a class="btn btn-secondary" href="<?php echo $link; ?>" aria-label="<?php echo $this->escape($aria); ?>">
                <?php echo '<span class="icon-chevron-' . $direction . '" aria-hidden="true"></span>'; ?>
                <?php echo $this->escape($label); ?>
            </a>
        <?php endif; ?>
    </p>
<?php endif; ?>
