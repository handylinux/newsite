<?php
/**
 * Витрина «ПРОИСХОЖДЕНИЯ» — вызывается из blog.php (диспетчер), когда у
 * категории в «Метки метаданных» есть маркер  origins-page .
 *
 * Данные каждой статьи:
 *   • «Интро-изображение» (вкладка «Изображения и ссылки») → левая половина
 *     карточки, персонаж на жёлтой панели bg-fon-3.png (панель natural size,
 *     по центру, не растягивается). Если интро-изображение не задано —
 *     берётся первая картинка из текста; нет и её — половина остаётся
 *     пустой жёлтой панелью;
 *   • вводный текст (до «Читать далее») → описание в правой половине
 *     (паттерн food-truck-pattern.jpg, падающая тень — как у перков);
 *   • полный текст статьи открывается по кнопке «Подробнее» (.cta) —
 *     ставится автоматически, ссылка ведёт на статью. Стиль кнопки —
 *     «РАЗДЕЛ A» custom.css (глобальный), здесь ничего не дублируется.
 *
 * Сетка: 2 карточки в ряду (≥992px), внутри карточки половины 6+6 (≥768px),
 * на мобильном всё стекуется в столбик. Стили — блок «ПРОИСХОЖДЕНИЯ»
 * в css/custom.css шаблона (см. assets/origins.css в репо).
 */

defined('_JEXEC') or die;

use Joomla\CMS\HTML\HTMLHelper;
use Joomla\CMS\Router\Route;
use Joomla\Component\Content\Site\Helper\RouteHelper;

/** @var \Joomla\Component\Content\Site\View\Category\HtmlView $this */

$sfx  = trim((string) $this->params->get('pageclass_sfx', ''));
$htag = $this->params->get('show_page_heading') ? 'h2' : 'h1';

// Все статьи блога единым списком (ведущие + вводные + ссылки).
$items = array_merge(
    $this->lead_items ?? [],
    $this->intro_items ?? [],
    $this->link_items ?? []
);

// В витрину попадают только происхождения: служебные материалы категории
// (лендинг «Происхождения», форум, «Как использовать удачу») отсеиваем по alias.
$skip = ['proiskhozhdeniya', 'forum', 'kak-ispolzovat-udachu'];
$items = array_values(array_filter($items, static function ($it) use ($skip) {
    return !in_array((string) ($it->alias ?? ''), $skip, true);
}));

// В витрину попадают только ПЕРЕСОБРАННЫЕ статьи: у них есть лид
// (<p class="descr orig-lead">) — он и идёт в карточку. Непересобранные
// (SPPB-статьи без лида) временно не показываем: пустые карточки выглядят
// поломкой. Пересобрали статью — карточка появилась.
$haslead = static function ($item): bool {
    return (bool) preg_match('#class="[^"]*orig-lead[^"]*"#', (string) ($item->introtext ?? ''));
};
$items = array_values(array_filter($items, $haslead));

// Тройной шеврон кнопки — та же разметка, под которую написан
// «РАЗДЕЛ A» custom.css (path.one/.two/.three складываются в «>»
// и раскрываются на hover).
$chev = '<svg width="36px" height="23px" viewBox="0 0 66 43" version="1.1" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    . '<g stroke="none" stroke-width="1" fill="none" fill-rule="evenodd">'
    . '<path class="one" d="M40.1543933,3.89485454 L43.9763149,0.139296592 C44.1708311,-0.0518420739 44.4826329,-0.0518571125 44.6771675,0.139262789 L65.6916134,20.7848311 C66.0855801,21.1718824 66.0911863,21.8050225 65.704135,22.1989893 C65.7000188,22.2031791 65.6958657,22.2073326 65.6916762,22.2114492 L44.677098,42.8607841 C44.4825957,43.0519059 44.1708242,43.0519358 43.9762853,42.8608513 L40.1545186,39.1069479 C39.9575152,38.9134427 39.9546793,38.5968729 40.1481845,38.3998695 C40.1502893,38.3977268 40.1524132,38.395603 40.1545562,38.3934985 L56.9937789,21.8567812 C57.1908028,21.6632968 57.193672,21.3467273 57.0001876,21.1497035 C56.9980647,21.1475418 56.9959223,21.1453995 56.9937605,21.1432767 L40.1545208,4.60825197 C39.9574869,4.41477773 39.9546013,4.09820839 40.1480756,3.90117456 C40.1501626,3.89904911 40.1522686,3.89694235 40.1543933,3.89485454 Z" fill="#FFFFFF"></path>'
    . '<path class="two" d="M20.1543933,3.89485454 L23.9763149,0.139296592 C24.1708311,-0.0518420739 24.4826329,-0.0518571125 24.6771675,0.139262789 L45.6916134,20.7848311 C46.0855801,21.1718824 46.0911863,21.8050225 45.704135,22.1989893 C45.7000188,22.2031791 45.6958657,22.2073326 45.6916762,22.2114492 L24.677098,42.8607841 C24.4825957,43.0519059 24.1708242,43.0519358 23.9762853,42.8608513 L20.1545186,39.1069479 C19.9575152,38.9134427 19.9546793,38.5968729 20.1481845,38.3998695 C20.1502893,38.3977268 20.1524132,38.395603 20.1545562,38.3934985 L36.9937789,21.8567812 C37.1908028,21.6632968 37.193672,21.3467273 37.0001876,21.1497035 C36.9980647,21.1475418 36.9959223,21.1453995 36.9937605,21.1432767 L20.1545208,4.60825197 C19.9574869,4.41477773 19.9546013,4.09820839 20.1480756,3.90117456 C20.1501626,3.89904911 20.1522686,3.89694235 20.1543933,3.89485454 Z" fill="#FFFFFF"></path>'
    . '<path class="three" d="M0.154393339,3.89485454 L3.97631488,0.139296592 C4.17083111,-0.0518420739 4.48263286,-0.0518571125 4.67716753,0.139262789 L25.6916134,20.7848311 C26.0855801,21.1718824 26.0911863,21.8050225 25.704135,22.1989893 C25.7000188,22.2031791 25.6958657,22.2073326 25.6916762,22.2114492 L4.67709797,42.8607841 C4.48259567,43.0519059 4.17082418,43.0519358 3.97628526,42.8608513 L0.154518591,39.1069479 C-0.0424848215,38.9134427 -0.0453206733,38.5968729 0.148184538,38.3998695 C0.150289256,38.3977268 0.152413239,38.395603 0.154556228,38.3934985 L16.9937789,21.8567812 C17.1908028,21.6632968 17.193672,21.3467273 17.0001876,21.1497035 C16.9980647,21.1475418 16.9959223,21.1453995 16.9937605,21.1432767 L0.15452076,4.60825197 C-0.0425130651,4.41477773 -0.0453986756,4.09820839 0.148075568,3.90117456 C0.150162624,3.89904911 0.152268631,3.89694235 0.154393339,3.89485454 Z" fill="#FFFFFF"></path>'
    . '</g></svg>';

// Текст карточки: только лид статьи (<p class="descr orig-lead">…</p>),
// а не весь интротекст (в статьях происхождений интротекст = шапка статьи).
$cardtext = static function ($item): string {
    // 1) короткое описание из «Метаданные → Описание» (как было на старой витрине)
    $md = trim((string) ($item->metadesc ?? ''));
    if ($md !== '') {
        return '<p>' . htmlspecialchars($md, ENT_QUOTES, 'UTF-8') . '</p>';
    }
    // 2) иначе — лид статьи
    $html = (string) ($item->introtext ?? '');
    if (preg_match('#<p[^>]*class="[^"]*orig-lead[^"]*"[^>]*>(.*?)</p>#is', $html, $m)) {
        return '<p>' . $m[1] . '</p>';
    }
    return $html;
};

// Картинка карточки: интро-изображение → первая картинка из текста.
$cardimg = static function ($item): string {
    $images = json_decode((string) ($item->images ?? ''), true);
    $src    = (string) ($images['image_intro'] ?? '');
    if ($src === '') {
        preg_match('#<img[^>]*src="([^"]+)"#i', (string) ($item->introtext ?? ''), $m);
        $src = (string) ($m[1] ?? '');
    }
    return $src;
};
?>
<div class="com-content-category-blog blog origins-blog<?php echo $sfx !== '' ? ' ' . $this->escape($sfx) : ''; ?>">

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

	<div class="origins-grid">
		<?php foreach (array_chunk($items, 2) as $rowItems) : ?>
			<div class="origins-row">
				<?php foreach ($rowItems as $item) :
					$link = Route::_(
						RouteHelper::getArticleRoute(
							isset($item->slug) ? $item->slug : ($item->id . ':' . $item->alias),
							$item->catid,
							$item->language ?? '*'
						)
					);
					$src = $cardimg($item);
					?>
					<article class="ocard">
						<div class="oimg">
							<?php if ($src !== '') : ?>
								<img src="<?php echo $this->escape($src); ?>"
									alt="<?php echo $this->escape($item->title); ?>" loading="lazy">
							<?php endif; ?>
						</div>
						<div class="otext">
							<h3><a href="<?php echo $link; ?>"><?php echo $this->escape($item->title); ?></a></h3>
							<?php echo $cardtext($item); ?>
							<div class="wrapper ocard-cta">
								<a class="cta" href="<?php echo $link; ?>">
									<span>Подробнее</span>
									<span><?php echo $chev; ?></span>
								</a>
							</div>
						</div>
					</article>
				<?php endforeach; ?>
			</div>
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
