#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_token_studio.py — «студия токенов»: один офлайн-файл для автора.

Что внутри (всё в одном HTML, интернет не нужен):
  - поиск по каталогу: «трость», «стимпак», «10-мм пистолета» → предмет,
    адрес страницы, синонимы, все падежи; клик по форме копирует {токен};
  - проверка текста: вставил статью — видно, какие токены станут ссылкой,
    какие ждут страницы, какие не распознаны (с подсказками «похоже на»);
  - предпросмотр: тот же HTML, что отдаст плагин на сайте.

Данные — datacache/catalog-index.json (его собирает build_catalog_index.py)
и plugins-src/f2d20/terms.json. Логика — assets/token-studio.js (та же
нормализация, что у плагина; тест: node tools/test_token_studio.js).

Запуск:
    python3 tools/build_catalog_index.py          # собрать индекс
    python3 tools/build_token_studio.py           # -> out/token-studio.html
    python3 tools/build_token_studio.py --open    # и открыть браузером
"""
import argparse
import json
import os
import sys
import webbrowser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, 'datacache', 'catalog-index.json')
TERMS = os.path.join(ROOT, 'plugins-src', 'f2d20', 'terms.json')
JS = os.path.join(ROOT, 'assets', 'token-studio.js')

TYPE_TITLES = {
    'weapon': 'Оружие', 'armor': 'Броня', 'power_armor': 'Силовая броня',
    'food': 'Еда', 'drink': 'Напитки', 'chem': 'Препараты',
    'magazine': 'Журналы', 'clothes': 'Одежда', 'goods': 'Общий товар',
    'oddity': 'Диковинки', 'junk': 'Хлам', 'bestiary': 'Бестиарий',
    'origin': 'Происхождения', 'table': 'Таблицы', 'currency': 'Валюта',
    'item': 'Предметы',
}

PAGE = '''<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Студия токенов — Fallout 2D20</title>
<style>
:root {
  --paper: #f8f1da; --cream: #ffebcd; --ink: #111; --accent: #f2c74b;
  --brown: #b15b23; --gray: #b9b1a5; --line: #d8cfb4;
}
* { box-sizing: border-box; }
body {
  margin: 0; background: #2b2b2b; color: var(--ink);
  font: 15px/1.5 Poppins, "Segoe UI", system-ui, -apple-system, sans-serif;
}
a { color: var(--brown); }
header {
  background: var(--ink); color: #fff; padding: 18px 22px;
  border-bottom: 4px solid var(--accent);
}
header h1 { margin: 0 0 4px; font-size: 22px; letter-spacing: .02em; }
header .meta { color: var(--gray); font-size: 13px; }
header .meta b { color: var(--accent); font-weight: 600; }
.wrap { max-width: 1180px; margin: 0 auto; padding: 18px 14px 60px; }
.panel {
  background: var(--paper); border: 2px solid #000; box-shadow: 6px 6px 0 var(--accent);
  padding: 16px 18px; margin-bottom: 18px;
}
.panel h2 { margin: 0 0 10px; font-size: 17px; text-transform: uppercase; letter-spacing: .04em; }
.panel h2 small { text-transform: none; letter-spacing: 0; font-weight: 400; color: #6b6142; }
.row { display: flex; gap: 10px; flex-wrap: wrap; }
input[type=search], textarea {
  width: 100%; font: inherit; padding: 10px 12px; border: 2px solid #000;
  background: #fff; border-radius: 0;
}
input[type=search]:focus, textarea:focus { outline: 3px solid var(--accent); outline-offset: -1px; }
textarea { min-height: 130px; resize: vertical; font-family: ui-monospace, Consolas, monospace; font-size: 13px; }
.chips { display: flex; gap: 6px; flex-wrap: wrap; margin: 10px 0 0; }
.chip {
  border: 1.5px solid #000; background: #fff; padding: 4px 10px; cursor: pointer;
  font-size: 13px; border-radius: 0;
}
.chip.on { background: var(--accent); }
.results { margin-top: 14px; }
.card {
  background: #fff; border: 2px solid #000; padding: 12px 14px; margin-bottom: 10px;
  box-shadow: 3px 3px 0 var(--line);
}
.card .name { font-size: 17px; font-weight: 600; }
.card .type {
  display: inline-block; font-size: 11px; text-transform: uppercase; letter-spacing: .05em;
  background: var(--ink); color: var(--accent); padding: 2px 7px; margin-left: 8px;
  vertical-align: 2px;
}
.card .url { font-family: ui-monospace, Consolas, monospace; font-size: 12.5px; color: #444; word-break: break-all; margin: 4px 0; }
.card .url.none { color: #a33; }
.card .why { color: #7a6f4d; font-size: 12.5px; }
.forms { display: flex; gap: 5px; flex-wrap: wrap; margin-top: 8px; }
.form-chip {
  border: 1px dashed #8a7f5c; background: var(--paper); padding: 2px 8px; cursor: copy;
  font-size: 12.5px;
}
.form-chip:hover { background: var(--accent); border-style: solid; }
table { border-collapse: collapse; width: 100%; font-size: 13.5px; }
th, td { border: 1px solid var(--line); padding: 6px 8px; text-align: left; vertical-align: top; }
th { background: var(--ink); color: #fff; font-weight: 500; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; }
tr.ok td.kind { color: #1c6b32; }
tr.planned td.kind { color: #8a6d1a; }
tr.miss td.kind { color: #a01b1b; }
.preview {
  background: #fff; border: 2px solid #000; padding: 12px; margin-top: 10px;
  max-height: 340px; overflow: auto;
}
.preview a.f2-tok { color: inherit; text-decoration: none; border-bottom: 1px dotted var(--brown); }
.preview .f2-miss { background: #ffe0e0; border-bottom: 1px dashed #c00; }
.preview .cd-icon { height: 1.2em; vertical-align: middle; }
.preview .dotted-tooltip { border-bottom: 1px dotted #999; }
.preview .tooltip-text { display: none; }
.empty { color: #7a6f4d; font-style: italic; }
.hint { font-size: 12.5px; color: #6b6142; margin-top: 6px; }
.copied { position: fixed; bottom: 18px; left: 50%; transform: translateX(-50%);
  background: var(--ink); color: var(--accent); padding: 8px 16px; font-size: 13px;
  opacity: 0; transition: opacity .2s; pointer-events: none; }
.copied.show { opacity: 1; }
@media (max-width: 720px) {
  .panel { padding: 12px; box-shadow: 4px 4px 0 var(--accent); }
  header h1 { font-size: 18px; }
}
</style>
</head>
<body>
<header>
  <h1>Студия токенов — Fallout 2D20</h1>
  <div class="meta">
    предметов: <b id="stat-items">—</b> ·
    словоформ: <b id="stat-keys">—</b> ·
    ждут страниц: <b id="stat-planned">—</b> ·
    собрано <span id="stat-built">—</span>
  </div>
</header>
<div class="wrap">

  <section class="panel">
    <h2>1. Поиск по каталогу <small>начните печатать: «трость», «стимпак», «10-мм пистолета»</small></h2>
    <input type="search" id="q" placeholder="что ищем в каталоге…" autocomplete="off">
    <div class="chips" id="types"></div>
    <div class="results" id="results"></div>
    <div class="hint">Клик по форме слова копирует токен <code>{…}</code> — его можно вставлять в статью как есть,
      в любом падеже. Токен станет ссылкой на сайте (плагин <code>plg_content_f2d20</code>).</div>
  </section>

  <section class="panel">
    <h2>2. Проверка текста <small>вставьте статью — покажем, что станет ссылкой</small></h2>
    <textarea id="text" placeholder="&lt;p&gt;Возьмите {боевой нож} и {10-мм пистолета}. Урон 6 {/CD}.&lt;/p&gt;"></textarea>
    <div class="results" id="report"></div>
    <div class="preview" id="preview"></div>
  </section>

  <section class="panel">
    <h2>3. Спорные формы <small>одна форма — разные предметы</small></h2>
    <div id="conflicts"></div>
  </section>

</div>
<div class="copied" id="copied">токен скопирован</div>

<script>/*__JS__*/</script>
<script>
var INDEX = F2.makeIndex(/*__DATA__*/);
document.getElementById('stat-items').textContent = INDEX.items.length;
document.getElementById('stat-keys').textContent = Object.keys(INDEX.keys).length;
document.getElementById('stat-planned').textContent = INDEX.items.filter(function (i) { return !i.url; }).length;
document.getElementById('stat-built').textContent = (INDEX.raw.built || '').slice(0, 10);

var TYPE_TITLES = /*__TYPES__*/;
var activeType = '';

/* ------------------------------------------------------------- копирование --- */
var copyTimer = null;
function copyToken(text) {
    var done = function () {
        var el = document.getElementById('copied');
        el.textContent = 'скопировано: ' + text;
        el.classList.add('show');
        clearTimeout(copyTimer);
        copyTimer = setTimeout(function () { el.classList.remove('show'); }, 1400);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, done);
    } else {
        var ta = document.createElement('textarea');
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand('copy'); } catch (e) {}
        document.body.removeChild(ta);
        done();
    }
}

/* ------------------------------------------------------------------ поиск --- */
function typesBar() {
    var counts = {};
    INDEX.items.forEach(function (it) { counts[it.type] = (counts[it.type] || 0) + 1; });
    var box = document.getElementById('types');
    var types = Object.keys(counts).sort(function (a, b) { return counts[b] - counts[a]; });
    box.innerHTML = '';
    var all = document.createElement('button');
    all.className = 'chip on';
    all.textContent = 'все (' + INDEX.items.length + ')';
    all.onclick = function () { activeType = ''; renderResults(); typesBar(); };
    box.appendChild(all);
    types.forEach(function (t) {
        var b = document.createElement('button');
        b.className = 'chip' + (activeType === t ? ' on' : '');
        b.textContent = (TYPE_TITLES[t] || t) + ' (' + counts[t] + ')';
        b.onclick = function () { activeType = (activeType === t ? '' : t); typesBar(); renderResults(); };
        box.appendChild(b);
    });
}

var searchTimer = null;
function renderResults() {
    var q = document.getElementById('q').value.trim();
    var box = document.getElementById('results');
    if (!q) {
        box.innerHTML = '<div class="empty">Введите слово или словосочетание — покажем предмет, адрес и все падежи.</div>';
        return;
    }
    var found = F2.search(q, INDEX, 20).filter(function (r) { return !activeType || r.item.type === activeType; });
    if (!found.length) {
        box.innerHTML = '<div class="empty">Ничего не найдено. Проверьте написание или добавьте синоним в overrides/catalog-index.json.</div>';
        return;
    }
    box.innerHTML = '';
    found.slice(0, 8).forEach(function (r) {
        var it = r.item;
        var card = document.createElement('div');
        card.className = 'card';
        var html = '<div><span class="name">' + F2.esc(it.name) + '</span>'
            + '<span class="type">' + F2.esc(TYPE_TITLES[it.type] || it.type) + '</span></div>'
            + '<div class="url' + (it.url ? '' : ' none') + '">'
            + (it.url ? F2.esc(it.url) : 'страницы пока нет — токен останется текстом') + '</div>'
            + '<div class="why">' + F2.esc(r.why) + ' · id <code>' + F2.esc(it.id) + '</code>'
            + (it.aliases && it.aliases.length ? ' · синонимы: ' + F2.esc(it.aliases.slice(0, 6).join(', ')) : '')
            + '</div>';
        card.innerHTML = html;
        var forms = document.createElement('div');
        forms.className = 'forms';
        var allForms = [it.name].concat(it.forms || []).filter(function (v, i, a) { return a.indexOf(v) === i; });
        allForms.slice(0, 24).forEach(function (f) {
            var chip = document.createElement('span');
            chip.className = 'form-chip';
            chip.textContent = '{' + f + '}';
            chip.title = 'скопировать токен';
            chip.onclick = function () { copyToken('{' + f + '}'); };
            forms.appendChild(chip);
        });
        card.appendChild(forms);
        if (it.count_forms) {
            var cf = document.createElement('div');
            cf.className = 'hint';
            cf.textContent = 'исчисляемые: 1 ' + it.count_forms.one + ' / 2 ' + it.count_forms.few
                + ' / 5 ' + it.count_forms.many;
            card.appendChild(cf);
        }
        box.appendChild(card);
    });
}

/* -------------------------------------------------------------- проверка --- */
var KIND_TITLES = {
    link: 'ссылка', planned: 'ждёт страницы', term: 'подсказка',
    cd: 'кубик', none: 'не найдено'
};

function renderCheck() {
    var text = document.getElementById('text').value;
    var box = document.getElementById('report');
    var prev = document.getElementById('preview');
    if (!text.trim()) {
        box.innerHTML = '<div class="empty">Вставьте текст статьи с токенами {…} — здесь появится отчёт.</div>';
        prev.innerHTML = '';
        return;
    }
    var rows = F2.scan(text, INDEX);
    var counts = { link: 0, planned: 0, term: 0, none: 0, cd: 0 };
    rows.forEach(function (r) { counts[r.kind] = (counts[r.kind] || 0) + 1; });
    var html = '<div class="hint">токенов: <b>' + rows.length + '</b> · ссылка: <b>' + counts.link
        + '</b> · ждут страницы: <b>' + counts.planned + '</b> · подсказка: <b>' + counts.term
        + '</b> · не найдено: <b>' + counts.none + '</b></div>';
    if (rows.length) {
        html += '<table><thead><tr><th>токен</th><th>что будет</th><th>куда ведёт / чем заменить</th></tr></thead><tbody>';
        rows.forEach(function (r) {
            var cls = r.kind === 'none' ? 'miss' : (r.kind === 'planned' ? 'planned' : 'ok');
            var target = '';
            if (r.item) {
                target = F2.esc(r.item.name) + (r.item.url ? ' — <code>' + F2.esc(r.item.url) + '</code>'
                    : ' — страницы пока нет');
            } else if (r.title) {
                target = 'подсказка «' + F2.esc(r.title) + '»';
            } else if (r.kind === 'cd') {
                target = 'иконка боевого кубика';
            } else if (r.suggest && r.suggest.length) {
                target = 'похоже: ' + r.suggest.map(function (s) {
                    return '<a href="#" data-token="' + F2.esc(s.item.name) + '">' + F2.esc(s.item.name) + '</a>';
                }).join(', ');
            } else {
                target = '— добавьте предмет или синоним в overrides/catalog-index.json';
            }
            html += '<tr class="' + cls + '"><td><code>{' + F2.esc(r.token) + '}</code></td>'
                + '<td class="kind">' + KIND_TITLES[r.kind] + '</td><td>' + target + '</td></tr>';
        });
        html += '</tbody></table>';
    }
    box.innerHTML = html;
    // клик по подсказке вставляет каноничное имя в токен
    Array.prototype.forEach.call(box.querySelectorAll('a[data-token]'), function (a) {
        a.onclick = function (e) {
            e.preventDefault();
            var name = a.getAttribute('data-token');
            var ta = document.getElementById('text');
            ta.value = ta.value.replace(/\{[^{}]*\}/, '{' + name + '}');
            renderCheck();
        };
    });
    var res = F2.renderHtml(text, INDEX, { unknown: 'mark' });
    prev.innerHTML = res.html;
}

/* ---------------------------------------------------------------- запуск --- */
typesBar();
renderResults();
document.getElementById('q').addEventListener('input', function () {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(renderResults, 120);
});
document.getElementById('text').addEventListener('input', function () {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(renderCheck, 200);
});

(function conflicts() {
    var box = document.getElementById('conflicts');
    var amb = (INDEX.conflicts || []).filter(function (c) { return !c.picked; });
    if (!amb.length) {
        box.innerHTML = '<div class="empty">Конфликтов нет: каждая форма ведёт к одному предмету.</div>';
        return;
    }
    var html = '<table><thead><tr><th>форма</th><th>кандидаты</th></tr></thead><tbody>';
    amb.slice(0, 60).forEach(function (c) {
        var names = c.items.map(function (id) {
            var it = INDEX.byId[id];
            return it ? '«' + F2.esc(it.name) + '» (' + F2.esc(TYPE_TITLES[it.type] || it.type) + ')' : id;
        }).join(', ');
        html += '<tr><td><code>' + F2.esc(c.form) + '</code></td><td>' + names + '</td></tr>';
    });
    html += '</tbody></table>' +
        '<div class="hint">Решается в <code>overrides/catalog-index.json</code>: ' +
        '<code>exclude_forms</code> убирает форму, <code>prefer</code> выбирает раздел.</div>';
    box.innerHTML = html;
})();
</script>
</body>
</html>
'''


def main(argv=None):
    ap = argparse.ArgumentParser(description='Собрать офлайн-студию токенов (out/token-studio.html).')
    ap.add_argument('--out', default=os.path.join(ROOT, 'out', 'token-studio.html'))
    ap.add_argument('--open', action='store_true', help='открыть в браузере после сборки')
    args = ap.parse_args(argv)

    index = {}
    if os.path.exists(INDEX):
        with open(INDEX, encoding='utf-8') as fh:
            index = json.load(fh)
    if 'items' not in index:
        sys.exit('нет %s — сначала: python3 tools/build_catalog_index.py' % INDEX)

    terms = {}
    if os.path.exists(TERMS):
        with open(TERMS, encoding='utf-8') as fh:
            terms = (json.load(fh) or {}).get('terms') or {}

    # в студию не тащим всё: формы/синонимы нужны, служебные поля — нет
    items = []
    for it in index['items']:
        items.append({k: it.get(k) for k in
                      ('id', 'name', 'type', 'url', 'aliases', 'forms',
                       'count_forms', 'countable', 'note')})
    data = {'built': index.get('built'), 'items': items,
            'keys': index.get('keys') or {},
            'terms': terms,
            'conflicts': index.get('conflicts') or []}

    with open(JS, encoding='utf-8') as fh:
        js = fh.read()
    html = (PAGE
            .replace('/*__JS__*/', js)
            .replace('/*__DATA__*/', json.dumps(data, ensure_ascii=False, separators=(',', ':')))
            .replace('/*__TYPES__*/', json.dumps(TYPE_TITLES, ensure_ascii=False)))

    out = args.out
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as fh:
        fh.write(html)
    size = os.path.getsize(out) / 1024.0
    print('%s — %d предметов, %.0f КБ' % (out, len(items), size))
    if args.open:
        webbrowser.open('file://' + os.path.abspath(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
