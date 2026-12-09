#!/usr/bin/env python3
"""
build_studio.py — собрать одноместную студию конвертации SPPB → чистый HTML.

Студия = один файл out/sppb-studio.html: внутри ядро sppb-convert.js, стили
sppb-blocks.css и скрипт sppb-blocks.js. Открывается двойным щелчком, работает
офлайн: вставил JSON из SPPB — получил разметку, превью и отчёт.

Запуск:  python3 tools/build_studio.py [--out out/sppb-studio.html]
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / 'assets'

SAMPLE = [
    {
        "id": "sec-1",
        "visibility": True,
        "settings": {"padding": {"xl": "45px 0px 25px 0px"}, "background_type": "none", "class": ""},
        "layout": "6+6",
        "columns": [
            {
                "id": "col-1", "class_name": "row-column", "visibility": True,
                "settings": {"padding": {"xl": "5px 5px 5px 5px"}},
                "width": {"xl": "50%", "lg": "50%", "md": "50%", "sm": "100%", "xs": "100%"},
                "addons": [
                    {"id": "a-h", "type": "element", "name": "el-heading", "visibility": True,
                     "settings": {"text": "ПРИМЕР ЗАГОЛОВКА", "tag": "h2",
                                  "alignment": {"xl": "left"}, "class": "sppb-addon-title", "__v": 2}},
                    {"id": "a-t", "type": "element", "name": "el-text", "visibility": True,
                     "settings": {"text": "<p>Абзац текста с <a href=\"/oruzhie\">ссылкой</a> и "
                                          "<strong>выделением</strong>. Разметка чистится от классов "
                                          "конструктора автоматически.</p>", "tag": "div",
                                  "alignment": {"xl": "left"}, "class": "sppb-addon-content", "__v": 2}},
                    {"id": "a-acc", "type": "repeatable", "name": "accordion", "visibility": True,
                     "settings": {"sp_accordion_item": [
                         {"title": "ПЕРВЫЙ ПУНКТ",
                          "content": [{"id": "nest-1", "name": "row", "type": "nested_row"}], "icon": ""},
                         {"title": "ВТОРОЙ ПУНКТ",
                          "content": [{"id": "nest-2", "name": "row", "type": "nested_row"}], "icon": ""}
                     ], "openitem": "hide", "style": "panel-custom"}}
                ]
            },
            {
                "id": "col-2", "class_name": "row-column", "visibility": True,
                "settings": {"padding": {"xl": "5px 5px 5px 5px"}},
                "width": {"xl": "50%", "lg": "50%", "md": "50%", "sm": "100%", "xs": "100%"},
                "addons": [
                    {"id": "a-img", "type": "element", "name": "el-image", "visibility": True,
                     "settings": {"image": {"src": "images/2022/10/16/fallout-4-svg-21.png",
                                            "width": 1162, "height": 491},
                                  "alt": "", "width": {"xl": {"value": 320, "unit": "px"}},
                                  "alignment": {"xl": "center"}, "__v": 1}},
                    {"id": "a-tbl", "type": "element", "name": "table_advanced", "visibility": True,
                     "settings": {
                         "sp_table_advanced_item": [
                             {"title": "ПАРАМЕТР", "content": [{"name": "text_block",
                                "settings": {"text": "<p>ПАРАМЕТР</p>"}}]},
                             {"title": "ЗНАЧЕНИЕ", "content": [{"name": "text_block",
                                "settings": {"text": "<p>ЗНАЧЕНИЕ</p>"}}]}
                         ],
                         "table_advanced_item": [
                             {"table_advanced_item": [
                                 {"title": "Урон", "content": [{"name": "text_block",
                                    "settings": {"text": "<p>5 DC</p>"}}]},
                                 {"title": "—", "content": [{"name": "text_block",
                                    "settings": {"text": "<p>2 DC за каждый эффект</p>"}}]}
                             ]}
                         ],
                         "turn_off_heading": 0}}
                ]
            }
        ]
    },
    {
        "id": "nest-1", "visibility": True, "layout": "12",
        "parent": {"rowId": "sec-1", "columnId": "col-1"}, "parent_addon": "a-acc", "index": 0,
        "settings": {"padding": {"xl": "0px 0px 0px 0px"}},
        "columns": [{"id": "n1c1", "visibility": True, "settings": {}, "width": {"xl": "100%"},
                     "addons": [{"id": "n1a1", "name": "el-text",
                                 "settings": {"text": "<p>Текст внутри первого пункта.</p>"}}]}]
    },
    {
        "id": "nest-2", "visibility": True, "layout": "12",
        "parent": {"rowId": "sec-1", "columnId": "col-1"}, "parent_addon": "a-acc", "index": 1,
        "settings": {"padding": {"xl": "0px 0px 0px 0px"}},
        "columns": [{"id": "n2c1", "visibility": True, "settings": {}, "width": {"xl": "100%"},
                     "addons": [{"id": "n2a1", "name": "el-text",
                                 "settings": {"text": "<p>Текст внутри второго пункта.</p>"}}]}]
    }
]

PAGE = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SPPB → чистый HTML · студия</title>
<style>
:root { --ink:#1b1b1b; --line:#d6cfc0; --paper:#fbf8f1; --accent:#b15b23; --accent2:#F2C74B; }
* { box-sizing: border-box; }
body {
    margin: 0; font: 15px/1.45 system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif;
    color: var(--ink); background: #efe9dc;
}
header {
    display: flex; flex-wrap: wrap; align-items: center; gap: 12px;
    padding: 12px 18px; background: #111; color: #fff;
}
header h1 { margin: 0; font-size: 17px; font-weight: 700; letter-spacing: .02em; }
header .hint { font-size: 12.5px; color: #bdb6a6; }
header .spacer { flex: 1 1 auto; }
header .tools { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
header .hint { max-width: 46ch; }
button {
    font: inherit; padding: 7px 14px; border: 0; border-radius: 5px;
    background: var(--accent2); color: #000; font-weight: 600; cursor: pointer;
}
button.ghost { background: #2b2b2b; color: #eee; font-weight: 400; }
button:hover { filter: brightness(.95); }
main { display: flex; gap: 0; height: calc(100vh - 54px); }
.pane { display: flex; flex-direction: column; min-width: 0; }
.pane-left { flex: 0 0 42%; border-right: 1px solid var(--line); background: #fff; }
.pane-right { flex: 1 1 auto; background: var(--paper); }
.pane-head {
    display: flex; align-items: center; gap: 8px; padding: 8px 12px;
    border-bottom: 1px solid var(--line); background: #f6f2e8; font-size: 13px; color: #5d5648;
}
.pane-head b { color: var(--ink); }
.pane-head .spacer { flex: 1 1 auto; }
.tabs button {
    background: transparent; color: #6a6459; font-weight: 500; padding: 5px 10px; border-radius: 4px;
}
.tabs button.on { background: #111; color: #fff; }
textarea {
    flex: 1 1 auto; width: 100%; border: 0; resize: none; padding: 14px;
    font: 13px/1.5 ui-monospace, SFMono-Regular, Consolas, monospace; color: #222; outline: none;
}
pre.code {
    flex: 1 1 auto; margin: 0; padding: 14px; overflow: auto; white-space: pre-wrap;
    font: 12.5px/1.55 ui-monospace, SFMono-Regular, Consolas, monospace; color: #1f2933;
    background: #fff;
}
.preview { flex: 1 1 auto; overflow: auto; padding: 22px; }
.preview-inner { background: #fff; padding: 18px 10px; border: 1px solid var(--line); }
.preview img { max-width: 100%; }
.preview img.img-missing {
    display: block; width: 100%; min-height: 56px; border: 1px dashed #c9c0ad;
    background: repeating-linear-gradient(45deg, #faf7ef, #faf7ef 8px, #f2ecdd 8px, #f2ecdd 16px);
    color: #8a8272; font-size: 12px; padding: 8px; height: auto;
}
.report { flex: 1 1 auto; overflow: auto; padding: 16px 18px; font-size: 14px; }
.report h3 { margin: 18px 0 8px; font-size: 14px; text-transform: uppercase; letter-spacing: .04em; }
.report table { border-collapse: collapse; font-size: 13.5px; }
.report td { padding: 3px 12px 3px 0; vertical-align: top; }
.report td.n { text-align: right; color: #6a6459; }
.report .warn { color: #b3261e; }
.report .note { margin: 0 0 6px; padding-left: 14px; text-indent: -14px; }
.report .bad { color: #b3261e; }
.hidden { display: none !important; }
label.chk { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; color: #5d5648; }
.foot { padding: 6px 12px; border-top: 1px solid var(--line); font-size: 12px; color: #6a6459; background: #f6f2e8; }
@media (max-width: 900px) { main { flex-direction: column; height: auto; } .pane-left { flex: 0 0 auto; border-right: 0; } textarea { min-height: 220px; } }
/* --- стили самих блоков (sppb-blocks.css) --- */
__BLOCKS_CSS__
</style>
</head>
<body>
<header>
    <h1>SPPB → чистый HTML</h1>
    <span class="hint">вставьте JSON страницы конструктора (или наберите новый) → «Собрать»</span>
    <span class="spacer"></span>
    <div class="tools">
        <label class="chk"><input type="checkbox" id="editorMode"> режим редактора</label>
        <button class="ghost" id="btnSample">Пример</button>
        <button class="ghost" id="btnFile">Загрузить .json</button>
        <button class="ghost" id="btnDownload">Скачать HTML</button>
        <input type="file" id="fileInput" accept=".json,.txt" class="hidden">
        <button id="btnBuild">Собрать (Ctrl+Enter)</button>
    </div>
</header>

<main>
    <div class="pane pane-left">
        <div class="pane-head"><b>JSON из SPPB</b><span class="spacer"></span><span id="jsonStat">—</span></div>
        <textarea id="json" spellcheck="false" placeholder='[{"id":"...","layout":"6+6","columns":[...]}]'></textarea>
        <div class="foot">Вставьте содержимое поля <code>content</code> из <code>jos_sppagebuilder</code> — или соберите новый блок по той же схеме.</div>
    </div>

    <div class="pane pane-right">
        <div class="pane-head">
            <span class="tabs" id="tabs">
                <button data-view="preview" class="on">Превью</button>
                <button data-view="html">HTML-фрагмент</button>
                <button data-view="report">Отчёт</button>
                <button data-view="assets">CSS и JS</button>
            </span>
            <span class="spacer"></span>
            <button class="ghost" id="btnCopy">Скопировать</button>
        </div>
        <div id="view-preview" class="preview"><div class="preview-inner"><div class="fb-wrap" id="preview"></div></div></div>
        <pre id="view-html" class="code hidden"></pre>
        <div id="view-report" class="report hidden"></div>
        <pre id="view-assets" class="code hidden"></pre>
    </div>
</main>

<style id="blocks-css" type="text/plain">__BLOCKS_CSS_PLAIN__</style>
<script id="blocks-js" type="text/plain">__BLOCKS_JS_PLAIN__</script>
<script>
__CONVERT_JS__
</script>
<script>
__BLOCKS_JS__
</script>
<script>
(function () {
    var $ = function (id) { return document.getElementById(id); };
    var last = { html: '', assets: '' };
    var view = 'preview';

    function setView(name) {
        view = name;
        ['preview', 'html', 'report', 'assets'].forEach(function (v) {
            $('view-' + v).classList.toggle('hidden', v !== name);
        });
        Array.prototype.forEach.call($('tabs').children, function (b) {
            b.classList.toggle('on', b.getAttribute('data-view') === name);
        });
    }

    function reportHtml(r) {
        var out = [];
        out.push('<h3>Итог</h3><table>');
        out.push('<tr><td>Секций (строк)</td><td class="n">' + r.sections + '</td></tr>');
        out.push('<tr><td>Колонок</td><td class="n">' + r.columns + '</td></tr>');
        var names = Object.keys(r.addons).sort();
        names.forEach(function (n) {
            var bad = !!r.unknown[n];
            out.push('<tr><td class="' + (bad ? 'warn' : '') + '">' + n + (bad ? ' — не распознан' : '') +
                '</td><td class="n">' + r.addons[n] + '</td></tr>');
        });
        out.push('</table>');
        if (r.notes.length) {
            out.push('<h3>Замечания</h3>');
            r.notes.forEach(function (n) { out.push('<p class="note">• ' + n + '</p>'); });
        }
        return out.join('');
    }

    function build() {
        var raw = $('json').value;
        var stat = $('jsonStat');
        try {
            var res = SPPBConvert.convert(raw, {});
            last.html = res.html;
            var wrap = $('preview');
            wrap.innerHTML = res.html;
            wrap.classList.toggle('fb-editor', $('editorMode').checked);
            $('view-html').textContent = res.html || '// пусто';
            $('view-report').innerHTML = reportHtml(res.report);
            stat.textContent = res.report.sections + ' строк · ' + res.report.columns + ' колонок · ' +
                Math.round(res.html.length / 1024 * 10) / 10 + ' КБ';
            stat.style.color = '#5d5648';
            if (window.FBBlocks) window.FBBlocks.init(document);
            Array.prototype.forEach.call(wrap.querySelectorAll('img'), function (img) {
                img.addEventListener('error', function () { img.classList.add('img-missing'); });
                if (img.complete && img.naturalWidth === 0) img.classList.add('img-missing');
            });
        } catch (e) {
            stat.textContent = 'ошибка разбора';
            stat.style.color = '#b3261e';
            $('view-report').innerHTML = '<h3>Ошибка</h3><p class="note bad">' + (e.message || e) + '</p>';
            setView('report');
        }
    }

    $('btnBuild').addEventListener('click', build);
    $('btnSample').addEventListener('click', function () {
        $('json').value = JSON.stringify(SAMPLE, null, 2);
        $('json').scrollTop = 0;
        build();
    });
    $('btnDownload').addEventListener('click', function () {
        if (!last.html) return;
        var N = String.fromCharCode(10), CLOSE = '<' + '/script>';
        var doc = '<!DOCTYPE html>' + N + '<html lang="ru"><head><meta charset="utf-8">' +
            '<meta name="viewport" content="width=device-width, initial-scale=1">' +
            '<style>' + document.getElementById('blocks-css').textContent + '</style></head><body>' + N +
            '<div class="fb-wrap">' + last.html + '</div>' + N + '<script>' +
            document.getElementById('blocks-js').textContent + CLOSE + '</body></html>';
        var a = document.createElement('a');
        a.href = URL.createObjectURL(new Blob([doc], { type: 'text/html;charset=utf-8' }));
        a.download = 'block.html';
        a.click();
        setTimeout(function () { URL.revokeObjectURL(a.href); }, 2000);
    });

    $('btnFile').addEventListener('click', function () { $('fileInput').click(); });
    $('fileInput').addEventListener('change', function (e) {
        var f = e.target.files && e.target.files[0];
        if (!f) return;
        var fr = new FileReader();
        fr.onload = function () { $('json').value = fr.result; $('json').scrollTop = 0; build(); };
        fr.readAsText(f);
    });
    $('editorMode').addEventListener('change', function () {
        $('preview').classList.toggle('fb-editor', this.checked);
        if (view !== 'preview') setView('preview');
    });
    $('tabs').addEventListener('click', function (e) {
        var b = e.target.closest('button');
        if (b) setView(b.getAttribute('data-view'));
    });
    $('btnCopy').addEventListener('click', function () {
        var map = { preview: last.html, html: last.html, report: $('view-report').innerText, assets: last.assets };
        var text = map[view] || '';
        var done = function () { $('btnCopy').textContent = 'Скопировано'; setTimeout(function () { $('btnCopy').textContent = 'Скопировать'; }, 1400); };
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, fallback);
        else fallback();
        function fallback() {
            var ta = document.createElement('textarea');
            ta.value = text; document.body.appendChild(ta); ta.select();
            try { document.execCommand('copy'); done(); } catch (e) {}
            document.body.removeChild(ta);
        }
    });
    document.addEventListener('keydown', function (e) {
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); build(); }
    });

    last.assets = __ASSETS_JSON__;
    var NL = String.fromCharCode(10);
    $('view-assets').textContent = '/* === sppb-blocks.css — в custom.css сайта === */' + NL + __CSS_JSON__ +
        NL + NL + '/* === sppb-blocks.js — в шаблон, один раз === */' + NL + __JS_JSON__;

    $('json').value = JSON.stringify(SAMPLE, null, 2);
    build();
})();
</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=str(ROOT / 'out' / 'sppb-studio.html'))
    args = ap.parse_args()

    conv = (ASSETS / 'sppb-convert.js').read_text(encoding='utf-8')
    css = (ASSETS / 'sppb-blocks.css').read_text(encoding='utf-8')
    js = (ASSETS / 'sppb-blocks.js').read_text(encoding='utf-8')
    sample = json.dumps(SAMPLE, ensure_ascii=False, indent=2)

    def safe(code):
        return code.replace('</script', '<\\/script')

    page = PAGE
    page = page.replace('__BLOCKS_CSS__', css)
    page = page.replace('__BLOCKS_CSS_PLAIN__', css)
    page = page.replace('__BLOCKS_JS_PLAIN__', js.replace('</script', '<\\/script'))
    page = page.replace('__CONVERT_JS__', safe(conv))
    page = page.replace('__BLOCKS_JS__', safe(js))
    page = page.replace('__ASSETS_JSON__', json.dumps(css + '\n\n' + js, ensure_ascii=False))
    page = page.replace('__CSS_JSON__', json.dumps(css, ensure_ascii=False))
    page = page.replace('__JS_JSON__', json.dumps(js, ensure_ascii=False))
    # пример лежит отдельным скриптом, чтобы не ломать кавычки внутри JS-строки
    page = page.replace('<script>\n(function () {', '<script>\nvar SAMPLE = ' + sample + ';\n(function () {')

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding='utf-8')
    print('собрано: %s (%.0f КБ)' % (out, len(page.encode()) / 1024))


if __name__ == '__main__':
    main()
