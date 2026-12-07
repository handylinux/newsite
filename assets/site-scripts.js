/* ============================================================================
   site-scripts.js — ВЕСЬ пользовательский JS сайта в одном файле.
   Файл кладётся в /templates/shaper_helixultimate/js/custom.js — Helix
   подключает его сам в <head> БЕЗ defer, поэтому весь код обёрнут
   в ready(): выполняется после готовности DOM.
   Исходники: репо f2d20-joomla-pages/assets/{catalog.js, site-scripts.js}

   Содержимое:
   1. Каталог (табы, аккордеоны, мобильные мод-таблицы, метка .catalog-page).
   2. Перки (cards-container / perks.json) — на страницах без перков
      просто пишет в консоль и выходит.
   ============================================================================ */

function ready(fn) {
  if (document.readyState !== 'loading') fn();
  else document.addEventListener('DOMContentLoaded', fn);
}

/* ==================== 1. КАТАЛОГ (catalog.js) ==================== */

ready(function () {

/* ============================================================================
   catalog.js — поведение каталога (табы, аккордеоны, мобильные мод-таблицы).
   Источник: утверждённые превью. Встраивается в шаблон сайта; в статьи
   НЕ попадает. Тулбар предпросмотра (pv-*) — только в превью, здесь его нет.

   Табы: смена панели = fade 150ms (opacity), без transform. Область
   переключения — свой .atabs-block: табы одной секции (система/Mk) не
   трогают панели других секций (например, безтабовой «обшивки»).
   Аккордеон: slide 400ms (аналог jQuery slideUp/slideDown, «шторка» —
   анимируется высота обёртки, контент статичен), caret 0.4s, открыт
   максимум 1 спойлер в пределах панели.
   Мод-таблицы: на ширине <768px класс .bt (транспонирование через CSS).
   ============================================================================ */
(function () {
  'use strict';

  /* страница каталога -> класс на контейнере статьи (для CSS-выравнивания
     кнопки «Назад в категорию», Joomla-заголовка и info-строки по ширине
     нашего контейнера 1140px; на остальных страницах класса нет) */
  var catRoot = document.querySelector('.catalog');
  if (catRoot) {
    (catRoot.closest('.item-page') || document.body).classList.add('catalog-page');
  }

  /* мобильная транспонировка мод-таблиц */
  function bt(on) {
    var t = document.querySelectorAll('table.bt-able');
    for (var i = 0; i < t.length; i++) t[i].classList.toggle('bt', on);
  }
  function auto() { bt(window.innerWidth < 768); }

  /* табы: панели переключаются только внутри своего .atabs-block */
  var blocks = document.querySelectorAll('.atabs-block');
  for (var b = 0; b < blocks.length; b++) (function (blk) {
    var tabs = blk.querySelectorAll('.atabs li');
    var panes = blk.querySelectorAll('.atab-pane');
    for (var i = 0; i < tabs.length; i++) (function (li) {
      li.addEventListener('click', function (e) {
        e.preventDefault();
        for (var j = 0; j < tabs.length; j++)
          tabs[j].classList.toggle('active', tabs[j] === li);
        for (var k = 0; k < panes.length; k++)
          panes[k].classList.remove('active', 'in');
        var p = document.getElementById(li.getAttribute('data-tab'));
        if (!p) return;
        p.classList.add('active');
        void p.offsetWidth;               /* перезапуск fade-перехода */
        p.classList.add('in');
      });
    })(tabs[i]);
  })(blocks[b]);

  /* аккордеон: slide 400ms, не более 1 открытого в панели */
  function aspOpen(el) {
    var b = el.querySelector('.asp-b');
    el.classList.add('open');
    if (!b.scrollHeight) { b.style.height = 'auto'; return; }
    b.style.height = '0px';
    void b.offsetHeight;
    b.style.height = b.scrollHeight + 'px';
    var fn = function (ev) {
      if (ev.target !== b) return;
      b.removeEventListener('transitionend', fn);
      if (el.classList.contains('open')) b.style.height = 'auto';
    };
    b.addEventListener('transitionend', fn);
  }
  function aspClose(el) {
    var b = el.querySelector('.asp-b');
    if (b.style.height === 'auto') {
      b.style.height = b.scrollHeight + 'px';
      void b.offsetHeight;
    }
    el.classList.remove('open');
    b.style.height = '0px';
  }
  var hs = document.querySelectorAll('.asp-h');
  for (var i = 0; i < hs.length; i++) hs[i].addEventListener('click', function () {
    var el = this.parentElement;
    var pane = el.closest('.atab-pane');
    var was = el.classList.contains('open');
    if (pane) {
      var all = pane.querySelectorAll('.asp');
      for (var j = 0; j < all.length; j++)
        if (all[j] !== el && all[j].classList.contains('open')) aspClose(all[j]);
    }
    if (was) aspClose(el); else aspOpen(el);
  });

  window.addEventListener('resize', auto);
  auto();
})();

});

/* ==================== 2. ПЕРКИ (перенесён из Custom JS) ==================== */

ready(function() {
    const container = document.getElementById('cards-container');
    if (!container) {
        console.error('Контейнер #cards-container не найден');
        return;
    }

    const jsonUrl = '/images/perks/perks.json';
    const imagesFolder = 'images/perks/images/';  // БЕЗ ведущего слеша!
    const attributes = ['СИЛ', 'ВОС', 'ВЫН', 'ХАР', 'ИНТ', 'ЛОВ', 'УДЧ'];

    let filterDiv = document.getElementById('filter-attributes');
    if (!filterDiv) {
        filterDiv = document.createElement('div');
        filterDiv.id = 'filter-attributes';
        container.parentNode.insertBefore(filterDiv, container);
    }

    fetch(jsonUrl)
        .then(response => {
            if (!response.ok) throw new Error('Ошибка загрузки JSON');
            return response.json();
        })
        .then(data => {
            container.innerHTML = '';

            data.forEach(card => {
                const cardElement = document.createElement('div');
                cardElement.classList.add('perk-card');
                cardElement.dataset.requirements = card.requirements || '';

                const diceIcon = '<img src="/images/CD.png" alt="Боевой Кубик" style="height:1.2em; vertical-align:middle; display:inline-block; margin:0 2px;">';
                const formattedDescription = (card.description || '').replace(/\bDC\b/g, diceIcon);

                // Формируем относительный путь (работает!)
                const imageSrc = `${imagesFolder}${card.id}.png`;

                cardElement.innerHTML = `
                    <div class="perk-card-header">${card.title}</div>
                    <div class="perk-card-body">
                        <div class="perk-card-image-col">
                            <img src="/${imageSrc}" alt="${card.title}" 
                                 onerror="this.onerror=null; this.src='${imagesFolder}default.png';">
                        </div>
                        <div class="perk-card-text-col">
                            <p><strong>Ранги:</strong> ${card.rank}</p>
                            <p><strong>Требования:</strong> ${card.requirements || 'Нет'}</p>
                            <div class="perk-card-desc">${formattedDescription}</div>
                        </div>
                    </div>
                `;
                container.appendChild(cardElement);
            });

            buildFilterUI(filterDiv, attributes);
        })
        .catch(error => {
            console.error('Не удалось загрузить данные:', error);
            container.innerHTML = '<p>Не удалось загрузить карточки.</p>';
        });

    function buildFilterUI(targetEl, attrs) {
        targetEl.innerHTML = '<span>Фильтр по атрибутам:</span>';
        attrs.forEach(attr => {
            const label = document.createElement('label');
            label.innerHTML = `<input type="checkbox" value="${attr}"> ${attr}`;
            label.querySelector('input').addEventListener('change', applyFilter);
            targetEl.appendChild(label);
        });
        const resetBtn = document.createElement('button');
        resetBtn.textContent = 'Сбросить';
        resetBtn.addEventListener('click', () => {
            targetEl.querySelectorAll('input[type="checkbox"]').forEach(cb => cb.checked = false);
            applyFilter();
        });
        targetEl.appendChild(resetBtn);
    }

    function applyFilter() {
        const checkedCbs = filterDiv.querySelectorAll('input[type="checkbox"]:checked');
        const activeFilters = Array.from(checkedCbs).map(cb => cb.value);
        const cards = container.querySelectorAll('.perk-card');
        cards.forEach(card => {
            const reqText = (card.dataset.requirements || '').trim().toUpperCase();
            const hasNoRequirements = !reqText || reqText === '—' || reqText === '-' || reqText === 'НЕТ' || reqText.includes('НЕТ ТРЕБОВАНИЙ');
            if (activeFilters.length === 0) {
                card.style.display = '';
            } else {
                const matches = activeFilters.some(attr => reqText.includes(attr));
                card.style.display = (hasNoRequirements || matches) ? '' : 'none';
            }
        });
    }
});
/* ============================================================================
   catalog.js — поведение каталога (табы, аккордеоны, мобильные мод-таблицы).
   Источник: утверждённые превью. Встраивается в шаблон сайта; в статьи
   НЕ попадает. Тулбар предпросмотра (pv-*) — только в превью, здесь его нет.

   Табы: смена панели = fade 150ms (opacity), без transform. Область
   переключения — свой .atabs-block: табы одной секции (система/Mk) не
   трогают панели других секций (например, безтабовой «обшивки»).
   Аккордеон: slide 400ms (аналог jQuery slideUp/slideDown, «шторка» —
   анимируется высота обёртки, контент статичен), caret 0.4s, открыт
   максимум 1 спойлер в пределах панели.
   Мод-таблицы: на ширине <768px класс .bt (транспонирование через CSS).
   ============================================================================ */
(function () {
  'use strict';

  /* мобильная транспонировка мод-таблиц */
  function bt(on) {
    var t = document.querySelectorAll('table.bt-able');
    for (var i = 0; i < t.length; i++) t[i].classList.toggle('bt', on);
  }
  function auto() { bt(window.innerWidth < 768); }

  /* табы: панели переключаются только внутри своего .atabs-block */
  var blocks = document.querySelectorAll('.atabs-block');
  for (var b = 0; b < blocks.length; b++) (function (blk) {
    var tabs = blk.querySelectorAll('.atabs li');
    var panes = blk.querySelectorAll('.atab-pane');
    for (var i = 0; i < tabs.length; i++) (function (li) {
      li.addEventListener('click', function (e) {
        e.preventDefault();
        for (var j = 0; j < tabs.length; j++)
          tabs[j].classList.toggle('active', tabs[j] === li);
        for (var k = 0; k < panes.length; k++)
          panes[k].classList.remove('active', 'in');
        var p = document.getElementById(li.getAttribute('data-tab'));
        if (!p) return;
        p.classList.add('active');
        void p.offsetWidth;               /* перезапуск fade-перехода */
        p.classList.add('in');
      });
    })(tabs[i]);
  })(blocks[b]);

  /* аккордеон: slide 400ms, не более 1 открытого в панели */
  function aspOpen(el) {
    var b = el.querySelector('.asp-b');
    el.classList.add('open');
    if (!b.scrollHeight) { b.style.height = 'auto'; return; }
    b.style.height = '0px';
    void b.offsetHeight;
    b.style.height = b.scrollHeight + 'px';
    var fn = function (ev) {
      if (ev.target !== b) return;
      b.removeEventListener('transitionend', fn);
      if (el.classList.contains('open')) b.style.height = 'auto';
    };
    b.addEventListener('transitionend', fn);
  }
  function aspClose(el) {
    var b = el.querySelector('.asp-b');
    if (b.style.height === 'auto') {
      b.style.height = b.scrollHeight + 'px';
      void b.offsetHeight;
    }
    el.classList.remove('open');
    b.style.height = '0px';
  }
  var hs = document.querySelectorAll('.asp-h');
  for (var i = 0; i < hs.length; i++) hs[i].addEventListener('click', function () {
    var el = this.parentElement;
    var pane = el.closest('.atab-pane');
    var was = el.classList.contains('open');
    if (pane) {
      var all = pane.querySelectorAll('.asp');
      for (var j = 0; j < all.length; j++)
        if (all[j] !== el && all[j].classList.contains('open')) aspClose(all[j]);
    }
    if (was) aspClose(el); else aspOpen(el);
  });

  window.addEventListener('resize', auto);
  auto();
})();
