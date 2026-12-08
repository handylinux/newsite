/* ============================================================
   ПЕРКИ: фильтр по атрибутам — БЛОК ДЛЯ js/custom.js ШАБЛОНА
   (добавить в конец файла; custom.js грузится на всех страницах).

   Договор:
   • панель — модуль Custom HTML с разметкой (вёрстка в модуле,
     стили #filter-attributes уже в custom.css — блок «ПЕРКИ»):

       <div id="filter-attributes">
         <span>Фильтр по атрибутам:</span>
         <label><input type="checkbox" value="СИЛ"> СИЛ</label>
         <label><input type="checkbox" value="ВОС"> ВОС</label>
         <label><input type="checkbox" value="ВЫН"> ВЫН</label>
         <label><input type="checkbox" value="ХАР"> ХАР</label>
         <label><input type="checkbox" value="ИНТ"> ИНТ</label>
         <label><input type="checkbox" value="ЛОВ"> ЛОВ</label>
         <label><input type="checkbox" value="УДЧ"> УДЧ</label>
         <button type="button" data-perk-reset>Сбросить</button>
       </div>

   • карточки — .perks-grid > .perk-card-item (blog_perks.php);
     в тексте статьи есть div.perk-card[data-req-attr][data-req-val].
   Правило: перки без требований видны всегда; совпадение — если
   в карточке есть ХОТЯ БЫ ОДИН из отмеченных атрибутов.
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
        var grid = document.querySelector('.perks-grid');
        if (!host || !grid) {
            return; /* не страница перков (или модуль не показан) */
        }

        var cards = Array.prototype.slice.call(
            grid.querySelectorAll('.perk-card-item')
        );
        if (!cards.length) {
            return;
        }

        function splitAttrs(s) {
            return (s || '').split(/[\s,;]+/)
                .map(function (x) { return x.trim(); })
                .filter(Boolean);
        }

        function cardAttrs(card) {
            var src = card.querySelector('[data-req-attr]');
            return src ? splitAttrs(src.getAttribute('data-req-attr')) : [];
        }

        function cardHasNoRequirements(card) {
            var src = card.querySelector('[data-req-val]');
            var v = src ? (src.getAttribute('data-req-val') || '').trim() : '';
            return v === '' || v === '0' || v === '—' || v === '-';
        }

        function applyFilter() {
            var active = Array.prototype.slice.call(
                host.querySelectorAll('input[type="checkbox"]:checked')
            ).map(function (cb) { return cb.value; });

            cards.forEach(function (card) {
                var show;
                if (active.length === 0) {
                    show = true;
                } else if (cardHasNoRequirements(card)) {
                    show = true;
                } else {
                    var ca = cardAttrs(card);
                    show = active.some(function (a) {
                        return ca.indexOf(a) !== -1;
                    });
                }
                card.style.display = show ? '' : 'none';
            });
        }

        host.addEventListener('change', applyFilter);

        var resetBtn = host.querySelector('[data-perk-reset]');
        if (resetBtn) {
            resetBtn.addEventListener('click', function () {
                host.querySelectorAll('input[type="checkbox"]')
                    .forEach(function (cb) { cb.checked = false; });
                applyFilter();
            });
        }
    });
})();
