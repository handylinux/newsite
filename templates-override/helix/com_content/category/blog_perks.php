<?php
/**
 * Витрина ПЕРКОВ — вызывается из blog.php (диспетчер), когда у категории
 * в «Метки метаданных» есть маркер  perks-page .
 *
 * Отличия от нативного блога:
 *   • выводит ВЕСЬ текст статьи (introtext + fulltext) — независимо от
 *     настроек show_intro и от того, в какое поле положен текст;
 *   • карточки в CSS-сетке (колонки задаёт Page Class: cols-3…cols-6;
 *     по умолчанию 2); стили — блок «ПЕРКИ» в css/custom.css шаблона;
 *   • якорь id="perk-<алиас>" на каждой карточке → ссылка /perki#nauka
 *     открывает блог и проскроллится к перку;
 *   • подключает js/perk.js — панель фильтра по атрибутам
 *     (атрибуты читаются из data-req-attr в тексте статей).
 */

defined('_JEXEC') or die;

use Joomla\CMS\HTML\HTMLHelper;
use Joomla\CMS\Router\Route;
use Joomla\Component\Content\Site\Helper\RouteHelper;

/** @var \Joomla\Component\Content\Site\View\Category\HtmlView $this */

// perk.js (фильтр по атрибутам) — только на категориях с маркером.
// Прямой тег: assets, добавленные во время рендера компонента, могут не
// попасть в уже отрендеренный head — <script> в теле срабатывает всегда.
echo '<script src="/templates/shaper_helixultimate/js/perk.js" defer></script>';

$sfx   = trim((string) $this->params->get('pageclass_sfx', ''));
$htag  = $this->params->get('show_page_heading') ? 'h2' : 'h1';

// Все статьи блога единым списком (ведущие + вводные + ссылки),
// чтобы «#leading/#intro» не дробили сетку.
$items = array_merge(
    $this->lead_items ?? [],
    $this->intro_items ?? [],
    $this->link_items ?? []
);
?>
<div class="com-content-category-blog blog perks-blog<?php echo $sfx !== '' ? ' ' . $this->escape($sfx) : ''; ?>">

	<?php if ($this->params->get('show_page_heading')) : ?>
		<div class="page-header">
			<h1> <?php echo $this->escape($this->params->get('page_heading')); ?> </h1>
		</div>
	<?php endif; ?>

	<?php if ($this->params->get('show_category_title', 1)) : ?>
		<<?php echo $htag; ?>><?php echo $this->escape($this->category->title); ?></<?php echo $htag; ?>>
	<?php endif; ?>

	<?php if ($this->params->get('show_description', 1) && $this->category->description) : ?>
		<div class="category-desc clearfix">
			<?php echo HTMLHelper::_('content.prepare', $this->category->description, '', 'com_content.category'); ?>
		</div>
	<?php endif; ?>

	<div id="perk-filter-panel"><div id="filter-attributes"></div></div>

	<div class="perks-grid">
		<?php foreach ($items as $item) :
			$link = Route::_(
				RouteHelper::getArticleRoute(
					isset($item->slug) ? $item->slug : ($item->id . ':' . $item->alias),
					$item->catid,
					$item->language ?? '*'
				)
			);
			?>
			<article class="perk-card-item" id="perk-<?php echo $this->escape($item->alias); ?>">
				<h2 class="perk-card-title">
					<a href="<?php echo $link; ?>"><?php echo $this->escape($item->title); ?></a>
				</h2>
				<div class="perk-card-content">
					<?php // Весь текст статьи независимо от разбивки intro/full ?>
					<?php echo $item->introtext . $item->fulltext; ?>
				</div>
			</article>
		<?php endforeach; ?>
	</div>

	<?php if (($this->params->def('show_pagination', 1) == 1 || ($this->params->get('show_pagination') == 2)) && ($this->pagination->pagesTotal > 1)) : ?>
		<div class="com-content-category-blog__navigation w-100">
			<?php if ($this->params->def('show_pagination_results', 1)) : ?>
				<p class="com-content-category-blog__counter counter float-md-end pt-3 pe-2">
					<?php echo $this->pagination->getPagesCounter(); ?>
				</p>
			<?php endif; ?>
			<div class="com-content-category-blog__pagination">
				<?php echo $this->pagination->getPagesLinks(); ?>
			</div>
		</div>
	<?php endif; ?>

</div>
