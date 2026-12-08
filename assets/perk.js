/* ============================================================
   perk.js — фильтр карточек перков по атрибутам (СИЛ/ВОС/ХАР/…).
   Подключается переопределением category/blog.php ТОЛЬКО на
   категориях с маркером «perks-page» в метаключевых словах.
   Панель: #perk-filter-panel > #filter-attributes (в разметке
   override). Карточки: .perks-grid > .perk-card-item, внутри —
   текст статьи с div.perk-card[data-req-attr][data-req-val].
   ============================================================ */
(function () {
    'use strict';

    function onReady(fn) {
        if (document.readyState !== 'loading') {
            fn();
        } else {
            document.addEventListener('DOMContentLoaded', fn);
        }
    }

    onReady(function () {
        var host = document.getElementById('filter-attributes');
        var panel = document.getElementById('perk-filter-panel');
        var grid = document.querySelector('.perks-grid');
        if (!host || !panel || !grid) {
            return; // не страница перков
        }

        var cards = Array.prototype.slice.call(
            grid.querySelectorAll('.perk-card-item')
        );
        if (!cards.length) {
            return;
        }

        /* --- собираем атрибуты из карточек (какие есть — такие и показываем) --- */
        var attrs = [];
        cards.forEach(function (card) {
            var src = card.querySelector('[data-req-attr]');
            if (!src) return;
            (src.getAttribute('data-req-attr') || '')
                .split(/[\s,;]+/)
                .forEach(function (a) {
                    a = a.trim();
                    if (a && attrs.indexOf(a) === -1) attrs.push(a);
                });
        });
        if (!attrs.length) {
            panel.style.display = 'none';
            return;
        }

        /* --- панель фильтра --- */
        host.innerHTML = '<span>Фильтр по атрибутам:</span>';
        attrs.forEach(function (attr) {
            var label = document.createElement('label');
            label.innerHTML =
                '<input type="checkbox" value="' + attr + '"> ' + attr;
            label.querySelector('input')
                .addEventListener('change', applyFilter);
            host.appendChild(label);
        });
        var resetBtn = document.createElement('button');
        resetBtn.textContent = 'Сбросить';
        resetBtn.addEventListener('click', function () {
            host.querySelectorAll('input[type="checkbox"]')
                .forEach(function (cb) { cb.checked = false; });
            applyFilter();
        });
        host.appendChild(resetBtn);

        /* --- логика фильтрации --- */
        function cardAttrs(card) {
            var src = card.querySelector('[data-req-attr]');
            if (!src) return [];
            return (src.getAttribute('data-req-attr') || '')
                .split(/[\s,;]+/)
                .map(function (s) { return s.trim(); })
                .filter(Boolean);
        }

        function cardHasRequirements(card) {
            var src = card.querySelector('[data-req-val]');
            var v = src ? (src.getAttribute('data-req-val') || '').trim() : '';
            return v !== '' && v !== '0' && v !== '—' && v !== '-';
        }

        function applyFilter() {
            var checked = Array.prototype.slice.call(
                host.querySelectorAll('input[type="checkbox"]:checked')
            ).map(function (cb) { return cb.value; });

            cards.forEach(function (card) {
                var show;
                if (checked.length === 0) {
                    show = true;
                } else if (!cardHasRequirements(card)) {
                    show = true; /* перки без требований видны всегда */
                } else {
                    var ca = cardAttrs(card);
                    show = checked.some(function (a) {
                        return ca.indexOf(a) !== -1;
                    });
                }
                card.style.display = show ? '' : 'none';
            });
        }
    });
})();
