#!/usr/bin/env node
/*
 * test_token_studio.js — проверка JS-логики студии (та же, что у плагина).
 * Запуск: node tools/test_token_studio.js
 *
 * Нормализация должна совпадать с Python (build_catalog_index.norm) и PHP
 * (PlgContentF2d20::norm). Фикстуры — общие: tools/test_catalog_index.py
 * проверяет те же строки на Python.
 */
const path = require('path');
const F2 = require(path.join(__dirname, '..', 'assets', 'token-studio.js'));

let failed = 0;
function eq(name, got, want) {
  const ok = JSON.stringify(got) === JSON.stringify(want);
  if (!ok) {
    failed++;
    console.log('FAIL ' + name + '\n  got:  ' + JSON.stringify(got) + '\n  want: ' + JSON.stringify(want));
  } else {
    console.log('ok   ' + name);
  }
}

// --- нормализация (те же фикстуры, что в test_catalog_index.py)
eq('norm/регистр', F2.norm('Боевой Нож'), 'боевой нож');
eq('norm/ё', F2.norm('Печёный дутень'), 'печеный дутень');
eq('norm/кавычки', F2.norm('«Тихое»'), 'тихое');
eq('norm/скобки-токена', F2.norm('{Боевой нож}'), 'боевой нож');
eq('norm/тире', F2.norm('Пистолет–пулемёт'), 'пистолет-пулемет');
eq('norm/пробелы', F2.norm('  Рюкзак   (малый)  '), 'рюкзак (малый)');
eq('norm/точка', F2.norm('Трость.'), 'трость');
eq('norm/nbsp', F2.norm('10\u00a0мм'), '10 мм');
eq('norm/пусто', F2.norm(null), '');

// --- резолв
const idx = F2.makeIndex({
  items: [
    { id: 'weapon:nozh', name: 'Боевой нож', type: 'weapon', url: '/o/nozh', aliases: ['ножик'], forms: ['Боевой нож', 'Боевого ножа'] },
    { id: 'drink:cola', name: 'Нюка-Кола', type: 'drink', url: null, aliases: [], forms: [] }
  ],
  keys: { 'боевой нож': 'weapon:nozh', 'боевого ножа': 'weapon:nozh', 'нюка-кола': 'drink:cola' },
  terms: { 'тихое': ['Тихое', 'подсказка'] },
  conflicts: []
});
eq('resolve/ссылка', F2.resolveToken('боевой нож', idx).kind, 'link');
eq('resolve/падеж', F2.resolveToken('Боевого ножа', idx).item.id, 'weapon:nozh');
eq('resolve/ждёт', F2.resolveToken('Нюка-Кола', idx).kind, 'planned');
eq('resolve/термин', F2.resolveToken('Тихое', idx).kind, 'term');
eq('resolve/кубик', F2.resolveToken('/CD', idx).kind, 'cd');
eq('resolve/явный', F2.resolveToken('weapon:nozh|ножа', idx).text, 'ножа');
eq('resolve/нет', F2.resolveToken('абракадабра', idx).kind, 'none');

// --- рендер
const r1 = F2.renderHtml('<p>{боевой нож} и {Тихое} {/CD}</p>', idx, { unknown: 'mark' });
eq('render/ссылка', /<a class="f2-tok" href="\/o\/nozh">боевой нож<\/a>/.test(r1.html), true);
eq('render/термин', /dotted-tooltip/.test(r1.html), true);
eq('render/кубик', /cd-icon/.test(r1.html), true);
const r2 = F2.renderHtml('<p>{абракадабра}</p>', idx, { unknown: 'mark' });
eq('render/miss', /f2-miss/.test(r2.html), true);
const r3 = F2.renderHtml('<p><a href="/x">{боевой нож}</a></p>', idx, { unknown: 'mark' });
eq('render/в ссылке', r3.html, '<p><a href="/x">{боевой нож}</a></p>');
const r4 = F2.renderHtml('<p><code>{боевой нож}</code></p>', idx, { unknown: 'mark' });
eq('render/в code', r4.html, '<p><code>{боевой нож}</code></p>');
const r5 = F2.renderHtml('<p>{Нюка-Кола}</p>', idx, {});
eq('render/ждёт страницы', r5.html, '<p>Нюка-Кола</p>');
eq('render/ждёт в списке', r5.planned.length, 1);

// --- поиск
const s = F2.search('боевого ножа', idx, 3);
eq('search/точная форма', s[0].item.id, 'weapon:nozh');
eq('search/пусто', F2.search('', idx, 3).length, 0);

console.log(failed ? '\nПРОВАЛЕНО: ' + failed : '\nвсё в порядке');
process.exit(failed ? 1 : 0);
