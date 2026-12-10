/*
 * token-studio.js — логика токенов каталога для студии (и для тестов).
 *
 * Три функции должны вести себя ТОЧНО как серверная часть:
 *   F2.norm          = PlgContentF2d20::norm            = build_catalog_index.norm
 *   F2.resolveToken  = PlgContentF2d20::replace (ссылки/подсказки)
 *   F2.search        = build_catalog_index.search (поиск по каталогу)
 *
 * Файл самодостаточный: работает в браузере (window.F2), в node (module.exports).
 */
(function (root, factory) {
    var api = factory();
    if (typeof module !== 'undefined' && module.exports) {
        module.exports = api;
    }
    if (root) {
        root.F2 = api;
    }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
    'use strict';

    /* ------------------------------------------------------- нормализация --- */
    // Нижний регистр, ё→е, кавычки долой, тире в дефис, схлопнуть пробелы,
    // срезать висячие точки/запятые. Та же логика в PHP и Python.
    function norm(text) {
        var s = String(text == null ? '' : text);
        s = s.replace(/Ё/g, 'е').replace(/ё/g, 'е');
        s = s.toLowerCase();
        s = s.replace(/[\u2013\u2014\u2212\u2011]/g, '-');
        s = s.replace(/[«»„“”"'`{}]/g, '');
        s = s.replace(/\u00a0/g, ' ');
        s = s.replace(/\s+/g, ' ');
        s = s.trim();
        return s.replace(/^[\s.,;:!?\-]+/, '').replace(/[\s.,;:!?\-]+$/, '');
    }

    /* ------------------------------------------------------------- индекс --- */
    function makeIndex(raw) {
        var items = raw.items || [];
        var byId = {};
        for (var i = 0; i < items.length; i++) {
            byId[items[i].id] = items[i];
        }
        return {
            raw: raw,
            items: items,
            byId: byId,
            keys: raw.keys || {},
            terms: raw.terms || {},
            conflicts: raw.conflicts || []
        };
    }

    /* ------------------------------------------------------------ резолв --- */
    // Возвращает {kind, item, text, title, tip}:
    //   kind: link | planned | term | cd | none
    function resolveToken(inner, idx) {
        var raw = String(inner == null ? '' : inner).trim();
        if (!raw) {
            return { kind: 'none' };
        }
        if (raw.toUpperCase() === '/CD') {
            return { kind: 'cd' };
        }
        // явный токен: {weapon:boevoj-nozh|ножа}
        var m = raw.match(/^([a-z_]+):(.+)$/);
        if (m) {
            var prefix = m[1];
            var rest = m[2].split('|');
            var ident = prefix === 'item' ? rest[0] : prefix + ':' + rest[0];
            var it = idx.byId[ident];
            if (it) {
                return {
                    kind: it.url ? 'link' : 'planned',
                    item: it,
                    text: rest.length > 1 && rest[1].trim() ? rest[1].trim() : null
                };
            }
            if (prefix !== 'item') {
                return { kind: 'none' };
            }
        }
        var key = norm(raw);
        var id = idx.keys[key];
        if (id && idx.byId[id]) {
            var item = idx.byId[id];
            return { kind: item.url ? 'link' : 'planned', item: item, text: null };
        }
        var term = idx.terms[key];
        if (term) {
            return { kind: 'term', title: term[0], tip: term[1] };
        }
        var trimmed = key.replace(/\s*(?:x|\d+)$/, '');
        if (trimmed !== key && idx.terms[trimmed]) {
            return { kind: 'term', title: idx.terms[trimmed][0], tip: idx.terms[trimmed][1] };
        }
        return { kind: 'none' };
    }

    /* ------------------------------------------------------------- поиск --- */
    function bigrams(s) {
        var out = {};
        for (var i = 0; i < s.length - 1; i++) {
            var g = s.substr(i, 2);
            out[g] = (out[g] || 0) + 1;
        }
        return out;
    }

    function dice(a, b) {
        if (a === b) {
            return 1;
        }
        if (a.length < 2 || b.length < 2) {
            return 0;
        }
        var A = bigrams(a);
        var B = bigrams(b);
        var inter = 0;
        var total = 0;
        for (var k in A) {
            if (Object.prototype.hasOwnProperty.call(A, k)) {
                total += A[k];
            }
        }
        for (var k2 in B) {
            if (Object.prototype.hasOwnProperty.call(B, k2)) {
                total += B[k2];
                if (A[k2]) {
                    inter += Math.min(A[k2], B[k2]);
                }
            }
        }
        return total ? (2 * inter) / total : 0;
    }

    function scoreWord(word, it) {
        var name = norm(it.name);
        if (!word) {
            return { score: 0, why: '' };
        }
        var aliases = (it.aliases || []).map(norm);
        var forms = (it.forms || []).map(norm);
        if (name === word) {
            return { score: 95, why: 'имя' };
        }
        if (aliases.indexOf(word) >= 0) {
            return { score: 92, why: 'синоним' };
        }
        if (forms.indexOf(word) >= 0) {
            return { score: 88, why: 'словоформа' };
        }
        var stem = word.replace(/(ами|ями|ов|ев|ей|ой|ый|ий|ая|ое|ые|ых|ам|ям|ах|ях|ом|ем|у|ю|а|я|ы|и|е|о)$/, '');
        if (stem.length > 3 && (name.indexOf(stem) === 0 || name.indexOf(' ' + stem) >= 0)) {
            return { score: 70, why: 'основа' };
        }
        if (word.length > 3 && name.indexOf(word) >= 0) {
            return { score: 65, why: 'часть имени' };
        }
        var r = Math.max(dice(word, name), aliases.length
            ? Math.max.apply(null, aliases.map(function (a) { return dice(word, a); })) : 0);
        if (r > 0.78) {
            return { score: Math.round(r * 60), why: 'похоже (' + Math.round(r * 100) + '%)' };
        }
        return { score: 0, why: '' };
    }

    // Семантический поиск: точная форма → имя → синоним → словоформа → основа →
    // по словам (порядок слов не важен) → похожесть (опечатки). Как в Python.
    function search(query, idx, limit) {
        var q = norm(query);
        if (!q) {
            return [];
        }
        var itemId = idx.keys[q];
        var words = q.split(' ').filter(Boolean);
        var best = [];
        for (var i = 0; i < idx.items.length; i++) {
            var it = idx.items[i];
            if (itemId && it.id === itemId) {
                best.push({ score: 100, why: 'точная форма', item: it });
                continue;
            }
            var good = [];
            for (var w = 0; w < words.length; w++) {
                var sc = scoreWord(words[w], it);
                if (sc.score > 0) {
                    good.push(sc);
                }
            }
            if (!good.length) {
                continue;
            }
            good.sort(function (a, b) { return b.score - a.score; });
            var top = good[0];
            var score = top.score;
            var why = top.why;
            if (good.length === words.length) {
                if (words.length > 1) {
                    why = 'все слова (' + why + ')';
                }
            } else {
                score = top.score * (0.62 + 0.38 * good.length / words.length);
            }
            if (score >= 60) {
                best.push({ score: Math.round(score), why: why, item: it });
            }
        }
        best.sort(function (a, b) {
            return b.score - a.score || a.item.name.length - b.item.name.length;
        });
        return best.slice(0, limit || 12);
    }

    /* ------------------------------------------------------------ рендер --- */
    // Снять кавычки, в том числе HTML-сущности (&laquo;/&quot;) — как в PHP.
    function unquote(s) {
        var q = ['&laquo;', '&raquo;', '&quot;', '&bdquo;', '&ldquo;', '&rdquo;',
                 '«', '»', '„', '“', '”', '"'];
        var out = String(s);
        for (var i = 0; i < q.length; i++) {
            if (out.indexOf(q[i]) === 0) {
                out = out.slice(q[i].length);
                break;
            }
        }
        for (var j = 0; j < q.length; j++) {
            if (out.slice(-q[j].length) === q[j]) {
                out = out.slice(0, -q[j].length);
                break;
            }
        }
        return out;
    }

    function esc(s) {
        return String(s == null ? '' : s)
            .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
    }

    // Разбор как у плагина: теги не трогаем, внутри <a>/<code> не вмешиваемся.
    function renderHtml(html, idx, opts) {
        opts = opts || {};
        var unknown = opts.unknown || 'mark';
        var out = [];
        var misses = [];
        var planned = [];
        var inLink = 0;
        var skip = 0;
        var re = /(<[^>]*>)|(\{[^{}]{1,80}\})|(«[^«»]{1,80}»)|(“[^“”]{1,80}”)|(&laquo;[^&]{1,80}&raquo;)|(&quot;[^&]{1,80}&quot;)/g;
        var last = 0;
        var m;
        while ((m = re.exec(html)) !== null) {
            out.push(html.slice(last, m.index));
            last = re.lastIndex;
            if (m[1]) {
                var tag = m[1].toLowerCase();
                if (/^<\s*(script|style|code|pre)\b/.test(tag)) {
                    skip++;
                } else if (/^<\/\s*(script|style|code|pre)\s*>/.test(tag)) {
                    skip = Math.max(0, skip - 1);
                } else if (/^<\s*a\b/.test(tag)) {
                    inLink++;
                } else if (/^<\/\s*a\s*>/.test(tag)) {
                    inLink = Math.max(0, inLink - 1);
                }
                out.push(m[1]);
                continue;
            }
            if (skip > 0 || inLink > 0) {
                out.push(m[0]);
                continue;
            }
            var brace = !!m[2];
            var raw = m[0];
            var inner = (brace ? raw.slice(1, -1) : unquote(raw)).trim();
            var res = resolveToken(inner, idx);
            if (res.kind === 'cd') {
                out.push('<img src="/images/CD.png" class="cd-icon" alt="Боевой кубик">');
            } else if (res.kind === 'link') {
                var text = res.text || inner;
                out.push('<a class="f2-tok" href="' + esc(res.item.url) + '">' + esc(text) + '</a>');
            } else if (res.kind === 'planned') {
                planned.push(inner);
                out.push(esc(res.text || inner));
            } else if (res.kind === 'term') {
                out.push('<span class="dotted-tooltip">«' + esc(res.title) + '»'
                    + '<span class="tooltip-text">' + esc(res.tip) + '</span></span>');
            } else if (brace) {
                misses.push(inner);
                if (unknown === 'keep') {
                    out.push(raw);
                } else if (unknown === 'text') {
                    out.push(esc(inner));
                } else {
                    out.push('<span class="f2-miss" title="токен не найден">' + esc(inner) + '</span>');
                }
            } else {
                out.push(raw);
            }
        }
        out.push(html.slice(last));
        return { html: out.join(''), misses: misses, planned: planned };
    }

    // Список токенов в тексте — для таблицы «что не сходится».
    function scan(text, idx) {
        var re = /\{([^{}]{1,80})\}/g;
        var rows = [];
        var m;
        while ((m = re.exec(text)) !== null) {
            var inner = m[1].trim();
            var res = resolveToken(inner, idx);
            rows.push({
                token: inner,
                kind: res.kind,
                item: res.item || null,
                title: res.title || null,
                suggest: res.kind === 'none' ? search(inner, idx, 3) : []
            });
        }
        return rows;
    }

    return {
        norm: norm,
        makeIndex: makeIndex,
        resolveToken: resolveToken,
        search: search,
        renderHtml: renderHtml,
        scan: scan,
        esc: esc
    };
});
