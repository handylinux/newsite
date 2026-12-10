<?php
/**
 * Переопределение вида «Список всех категорий» (com_content, view=categories).
 * Joomla 5 · Helix Ultimate · разметка плиток:
 *   заголовок-ссылка → картинка → кнопка «Подробнее» со шевроном.
 *
 * Вся стилизация — в custom.css (Раздел B), который вставляется в Helix:
 *   Template Options → Custom Code → Custom CSS
 *   (или файл templates/shaper_helixultimate/css/custom.css).
 *
 * Файл: templates/shaper_helixultimate/html/com_content/categories/default.php
 */

defined('_JEXEC') or die;

use Joomla\CMS\HTML\HTMLHelper;

/** @var \Joomla\Component\Content\Site\View\Categories\HtmlView $this */
?>
<div class="com-content-categories categories-list ccard">
    <?php // Заголовок страницы (параметр пункта меню «Показать заголовок страницы») ?>
    <?php if ($this->params->get('show_page_heading')) : ?>
        <h1 class="ccard__page-heading"><?php echo $this->escape($this->params->get('page_heading')); ?></h1>
    <?php endif; ?>

    <?php // Кнопка «Назад в категорию: {родитель}» — только для дочерних категорий
          // (Оружие → Снаряжение, Силовая броня → Броня …). См. _back_to_parent.php ?>
    <?php
    require_once __DIR__ . '/../_back_to_parent.php';
    $backLang = (($this->parent->language ?? '*') === '*') ? '' : (string) $this->parent->language;
    echo helix_back_to_parent_html((int) ($this->parent->id ?? 0), $backLang);
    ?>

    <?php // Описание корневого раздела (параметр пункта меню «Показывать описание») ?>
    <?php if ($this->params->get('show_base_description')) : ?>
        <?php if ($this->params->get('categories_description')) : ?>
            <div class="ccard__base-desc category-desc">
                <?php echo HTMLHelper::_('content.prepare', $this->params->get('categories_description'), '', 'com_content.categories'); ?>
            </div>
        <?php elseif ($this->parent->description) : ?>
            <div class="ccard__base-desc category-desc">
                <?php echo HTMLHelper::_('content.prepare', $this->parent->description, '', $this->parent->extension . '.categories'); ?>
            </div>
        <?php endif; ?>
    <?php endif; ?>

    <?php // Сетка плиток категорий (default_items.php) ?>
    <?php echo $this->loadTemplate('items'); ?>
</div>