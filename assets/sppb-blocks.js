/* ============================================================================
   sppb-blocks.js — поведение блоков .fb-* (аккордеоны и вкладки).
   ~1.5 КБ, без зависимостей. Правило каталога: открыт максимум один спойлер
   в группе, «шторка» 400 мс, вкладки — fade 150 мс (обе анимации в CSS).

   Подключать один раз на страницу (или на весь сайт через шаблон).
   Разметку генерирует sppb-convert.js, руками править не нужно.
   ============================================================================ */
(function () {
    'use strict';

    function closest(el, sel) {
        while (el && el !== document) {
            if (el.matches && el.matches(sel)) return el;
            el = el.parentNode;
        }
        return null;
    }

    /* --- аккордеон: одна группа = один открытый пункт -------------------- */
    function toggleAccordion(btn, group) {
        var item = btn.parentNode;
        var body = item.querySelector('.fb-acc-body');
        if (!body) return;
        var isOpen = btn.getAttribute('aria-expanded') === 'true';

        if (!isOpen) {
            var open = group.querySelectorAll('.fb-acc-head[aria-expanded="true"]');
            for (var i = 0; i < open.length; i++) {
                open[i].setAttribute('aria-expanded', 'false');
                var b = open[i].parentNode.querySelector('.fb-acc-body');
                if (b) b.hidden = true;
            }
        }
        btn.setAttribute('aria-expanded', isOpen ? 'false' : 'true');
        body.hidden = isOpen;
    }

    function activateTab(btn) {
        var tabs = closest(btn, '[data-fb-tabs]');
        if (!tabs) return;
        var idx = btn.getAttribute('data-fb-tab');
        var nav = tabs.querySelectorAll('.fb-tab');
        for (var i = 0; i < nav.length; i++) {
            nav[i].setAttribute('aria-selected', nav[i] === btn ? 'true' : 'false');
        }
        var panes = tabs.querySelectorAll('.fb-tabpane');
        for (var j = 0; j < panes.length; j++) {
            panes[j].hidden = panes[j].getAttribute('data-fb-pane') !== idx;
        }
    }

    function onClick(e) {
        var head = closest(e.target, '.fb-acc-head');
        if (head) {
            var group = closest(head, '[data-fb-acc]');
            if (group) { toggleAccordion(head, group); e.preventDefault(); }
            return;
        }
        var tab = closest(e.target, '.fb-tab');
        if (tab) { activateTab(tab); e.preventDefault(); }
    }

    function init(scope) {
        scope = scope || document;
        if (scope.addEventListener) scope.addEventListener('click', onClick);
        // пункт «открыт по умолчанию» (openitem=show в SPPB)
        var first = scope.querySelectorAll('[data-fb-acc][data-open="first"]');
        for (var i = 0; i < first.length; i++) {
            var head = first[i].querySelector('.fb-acc-head');
            if (head && head.getAttribute('aria-expanded') !== 'true') {
                head.setAttribute('aria-expanded', 'true');
                var body = head.parentNode.querySelector('.fb-acc-body');
                if (body) body.hidden = false;
            }
        }
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { init(document); });
    else init(document);

    window.FBBlocks = { init: init };
})();
