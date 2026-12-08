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
    /* группа = вкладка каталога, плашка черт (.note-block) или ряд комплектов (.load-row);
       правило общее: открыт ровно один спойлер на группу */
    var pane = el.closest('.atab-pane, .note-block, .load-row');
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
