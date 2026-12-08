<?php
/**
 * @package     Joomla.Site
 * @subpackage  com_content
 *
 * Альтернативный layout ДЛЯ ПЕРКОВ (категория perki).
 * НЕ заменяет blog.php: подключается выбором пункта меню
 * «Категория → Perks» (perks.php) — другие блоги сайта не затронуты.
 *
 * Что делает иначе, чем штатный блог:
 *  - выводит ВЕСЬ текст статьи (introtext + fulltext), независимо
 *    от настроек show_intro и от того, в какое поле положен текст;
 *  - карточки в сетке: колонки управляются Page Class пункта меню
 *    (cols-2 … cols-6), по умолчанию 2;
 *  - разметка под CSS перков (templates …/css/custom.css, блок ПЕРКИ):
 *    .perks-grid / .perk-card-item / .perk-card-title.
 */

defined('_JEXEC') or die;

use Joomla\CMS\Layout\LayoutHelper;
use Joomla\CMS\Router\Route;
use Joomla\Component\Content\Site\Helper\RouteHelper;

/** @var \Joomla\Component\Content\Site\View\Category\HtmlView $this */

$params = $this->params;
$sfx    = trim((string) $params->get('pageclass_sfx', ''));
?>
<div class="com-content-category-blog perks-blog<?php echo $sfx !== '' ? ' ' . $this->escape($sfx) : ''; ?>">

	<?php if ($params->get('show_page_heading')) : ?>
		<div class="page-header">
			<h1> <?php echo $this->escape($params->get('page_heading')); ?> </h1>
		</div>
	<?php endif; ?>

	<?php if ($params->get('show_cat_description') && !empty($this->category->description)) : ?>
		<div class="category-desc clearfix"> <?php echo $this->category->description; ?> </div>
	<?php endif; ?>

	<div class="perks-grid">
		<?php foreach ($this->items as $item) :
			$link = Route::_(
				RouteHelper::getArticleRoute(
					isset($item->slug) ? $item->slug : ($item->id . ':' . $item->alias),
					$item->catid,
					$item->language ?? '*'
				)
			);
			?>
			<article class="perk-card-item" itemscope itemtype="https://schema.org/Article">
				<h2 class="perk-card-title" itemprop="headline">
					<a href="<?php echo $link; ?>"><?php echo $this->escape($item->title); ?></a>
				</h2>
				<?php // Весь текст статьи: introtext + fulltext без разбивки ?>
				<div class="perk-card-content" itemprop="articleBody">
					<?php echo $item->introtext . $item->fulltext; ?>
				</div>
			</article>
		<?php endforeach; ?>
	</div>

	<?php if ($this->pagination->pagesTotal > 1) : ?>
		<div class="perks-pagination">
			<?php echo $this->pagination->getListFooter(); ?>
		</div>
	<?php endif; ?>

</div>
