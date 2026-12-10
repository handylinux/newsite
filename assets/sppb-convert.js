/* ============================================================================
   sppb-convert.js — SPPB JSON → чистый HTML проекта (без SPPB и без Helix).

   Одно ядро для двух входов:
     • браузер  — студия out/sppb-studio.html (см. tools/build_studio.py)
     • node     — node assets/sppb-convert.js page.json [--out frag.html] [--standalone]
   Зависимостей нет. Разметка — классы .fb-* (fallout block), стили в sppb-blocks.css.

   Что понимает (это весь набор аддонов, реально встречающийся на старом сайте,
   инвентарь по 366 страницам jos_sppagebuilder):
     section/row (12-колоночная сетка из settings.layout), column, nested_row,
     el-heading, el-text, el-image, div (пустой контейнер), accordion, tab,
     table_advanced (+ текст-блоки в ячейках = text_block).

   Что делает с оформлением: секционные padding/margin/фон/класс — в inline-стиль
   секции; выравнивание/скрытие аддонов — в классы; внешние ссылки и картинки —
   в абсолютные пути сайта. Всё, что не распознано, попадает в отчёт, а не молча
   теряется.
   ============================================================================ */
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.SPPBConvert = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  /* ---------------------------------------------------------------- утилиты */

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function txt(s) {
    return String(s == null ? '' : s).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  }

  function attr(obj) {
    var out = [];
    for (var k in obj) {
      var v = obj[k];
      if (v === '' || v == null || v === false) continue;
      out.push(k + '="' + esc(v) + '"');
    }
    return out.length ? ' ' + out.join(' ') : '';
  }

  // значение «на все брейкпоинты одинаково» или конкретный xl
  function xl(v) {
    if (v == null || v === '') return '';
    if (typeof v === 'string' || typeof v === 'number') return String(v).trim();
    if (typeof v === 'object') {
      var order = ['xl', 'lg', 'md', 'sm', 'xs'];
      for (var i = 0; i < order.length; i++) {
        var w = v[order[i]];
        if (typeof w === 'string' && w.trim()) return w.trim();
      }
    }
    return '';
  }

  // "0px 0px 0px 0px" → true (такой отступ не пишем)
  function isZeroBox(v) {
    return /^[\s0.,px%]*$/.test(String(v)) && /0/.test(String(v));
  }

  // box-значение из SPPB: "px 0px 75px 0px" (битое) → отбрасываем целиком,
  // "0px 0px 0px 0px" → пустая строка, нормальное → как есть
  function sanBox(v) {
    var s = String(v == null ? '' : v).replace(/\s+/g, ' ').trim();
    if (!s) return '';
    var parts = s.split(' ');
    if (parts.length > 4) return '';
    var ok = parts.every(function (p) { return /^-?\d+(\.\d+)?(px|em|rem|%|vw|vh|pt)?$/.test(p); });
    if (!ok) return '';
    if (!/[1-9]/.test(s)) return '';
    return s;
  }

  function on(v) {
    return v === 1 || v === '1' || v === true || v === 'true';
  }

  /* ------------------------------------------------------- разбор структуры */

  // settings бывает и объектом, и (в кривых старых записях) строкой
  function S(o) {
    var s = o && o.settings;
    return s && typeof s === 'object' ? s : {};
  }

  function indexById(sections) {
    var map = {};
    sections.forEach(function (s) {
      if (s && s.id) map[s.id] = s;
    });
    return map;
  }

  // "6+6" | "4,8" | "6.0+6.0" | "12+10+2" → [6,6]
  function parseLayout(layout, count) {
    var str = String(layout == null ? '' : layout).replace(/\s+/g, '');
    var parts = str.split(/[+,]/).map(parseFloat).filter(function (n) { return !isNaN(n) && n > 0; });
    if (!parts.length) {
      parts = [];
      for (var i = 0; i < (count || 1); i++) parts.push(12 / (count || 1));
    }
    var sum = parts.reduce(function (a, b) { return a + b; }, 0);
    // нормализуем к 100%: у старых страниц встречается сумма ≠ 12
    return parts.map(function (p) { return Math.round((p / sum) * 10000) / 100; });
  }

  /* ------------------------------------------------ чистка HTML внутри текста */

  function cleanInner(html, rep) {
    if (!html) return '';
    var out = String(html);

    // мусорные классы конструктора
    out = out.replace(/\s*class="([^"]*)"/g, function (m, cls) {
      var kept = cls.split(/\s+/).filter(function (c) {
        if (!c) return false;
        if (/^sppb-/.test(c) || /^mce-/.test(c) || c === 'mce-item-table') { rep.msppb++; return false; }
        return true;
      });
      return kept.length ? ' class="' + kept.join(' ') + '"' : '';
    });

    // пустые инлайн-стили и стили конструктора
    out = out.replace(/(\s)style="([^"]*)"/g, function (m, sp, st) {
      if (!st.replace(/\s|;/g, '')) return '';
      if (/sppb|margin|padding/i.test(st)) { rep.mstyle++; return ''; }
      return sp + 'style="' + st + '"';
    });

    // мусор JCE-таблиц и прочих вставок из редактора
    out = out.replace(/\s(mce-[a-z-]+|data-mce-[a-z-]+|data-mce-)(="[^"]*")?/g, '');
    out = out.replace(/<(table|td|th|tr)\b([^>]*?)\s(border|cellpadding|cellspacing|width|height)="[^"]*"/gi, '<$1$2');
    // «сырые» таблицы внутри текста (вставленные в JCE) — приводим к палитре проекта
    out = out.replace(/<table\b[\s\S]*?<\/table>/gi, function (tbl) {
      rep.mtable++;
      return normalizeTable(tbl);
    });

    out = out.replace(/<\/?span\b[^>]*>/g, '');
    // пустые абзацы
    out = out.replace(/<p>(\s|&nbsp;|<br\s*\/?>)*<\/p>/gi, '');

    // ссылки на старый домен
    out = out.replace(/https?:\/\/(www\.)?fallout-2d20\.ru/gi, function (m) {
      rep.mlink++;
      return '';
    });
    return out.trim();
  }

  // таблица, вставленная в текст руками: снимаем авторские инлайн-стили
  // (иначе чёрный фон + чёрный текст = невидимые буквы) и отдаём палитре проекта
  function normalizeTable(tbl) {
    var t = tbl;
    t = t.replace(/<(table|thead|tbody|tfoot|tr|td|th)\b([^>]*)>/gi, function (m, tag, rest) {
      var center = /text-align:\s*center/i.test(rest);
      rest = rest.replace(/\s(style|class|border|cellpadding|cellspacing|width|height|align|bgcolor|data-[a-z-]+)="[^"]*"/gi, '');
      rest = rest.replace(/\s(data-[a-z-]+)/gi, '');
      if (center && (tag === 'td' || tag === 'th')) {
        rest += (/class="/.test(rest) ? '' : ' class="fb-center"');
      }
      return '<' + tag + rest + '>';
    });
    t = t.replace(/<table\b/i, '<table class="fb-table"');
    return '<div class="fb-table-wrap">' + t + '</div>';
  }

  /* ---------------------------------------- типографика аддона (SPPB 5/7) */

  // {"size":{"xl":{"value":"19","unit":"px"}}} → "19px"
  function xlSize(v) {
    if (!v) return '';
    var o = v.xl && typeof v.xl === 'object' ? v.xl : v;
    if (!o || o.value == null || String(o.value).trim() === '') return '';
    var num = String(o.value).replace(/[^\d.]/g, '');
    if (!num) return '';
    return num + (o.unit || 'px');
  }

  function typoStyle(t) {
    if (!t || typeof t !== 'object') return [];
    var css = [];
    var size = xlSize(t.size);
    if (size) css.push('font-size:' + size);
    var lh = xlSize(t.line_height);
    if (lh) css.push('line-height:' + lh);
    var ls = xlSize(t.letter_spacing);
    if (ls && ls !== '0px') css.push('letter-spacing:' + ls);
    if (t.weight) css.push('font-weight:' + t.weight);
    if (on(t.uppercase)) css.push('text-transform:uppercase');
    if (on(t.italic)) css.push('font-style:italic');
    if (on(t.underline)) css.push('text-decoration:underline');
    return css;
  }

  function shadowCss(sh) {
    if (!sh || typeof sh !== 'object' || !on(sh.enabled)) return '';
    var parts = [sh.ho || 0, sh.vo || 0, sh.blur || 0, sh.spread || 0].map(function (n) {
      return /px$/.test(String(n)) ? n : (Number(n) || 0) + 'px';
    });
    return 'text-shadow:' + parts.join(' ') + ' ' + (sh.color || 'rgba(0,0,0,.4)');
  }

  // ссылка заголовка: url переносим, ссылку на материал Joomla — только отчётом
  function headingLink(link, rep) {
    if (!link || typeof link !== 'object') return null;
    if (link.url) return link.url;
    if (link.page) { rep.notes.push('Заголовок ссылается на материал Joomla #' + link.page + ' — подставьте адрес нового сайта.'); return null; }
    if (link.menu) { rep.notes.push('Заголовок ссылается на пункт меню Joomla («' + link.menu + '») — подставьте адрес.'); return null; }
    return null;
  }

  /* ------------------------------------------- оформление аддона (SPPB 7)
     В этом формате актуальные настройки вида лежат в settings.legacy_source.settings
     (global_padding, global_background_*, global_text_color, рамки). Верхний
     уровень хранит только содержимое и типографику. Поэтому читаем «сначала
     верхний уровень, если он не пуст, затем legacy» — иначе пропадают баннеры
     и отступы старого сайта. */

  function has(v) {
    if (v == null || v === '' ) return false;
    if (typeof v === 'object') return Object.keys(v).length > 0;
    return true;
  }

  function pick(st, key) {
    if (has(st[key])) return st[key];
    var ls = st.legacy_source && typeof st.legacy_source === 'object' ? st.legacy_source.settings : null;
    if (ls && has(ls[key])) return ls[key];
    return '';
  }

  function colorOf(v) {
    if (!v) return '';
    if (typeof v === 'string') return v;
    if (typeof v === 'object' && v.color) return v.color;
    return '';
  }

  function visualStyle(st, rep) {
    var css = [];
    var pad = sanBox(xl(pick(st, 'global_padding')));
    if (pad) css.push('padding:' + pad);
    var mar = sanBox(xl(st.padding));
    if (mar) css.push('padding:' + mar);
    var mg = sanBox(xl(pick(st, 'global_margin')));
    if (mg) css.push('margin:' + mg);

    var bgType = pick(st, 'global_background_type');
    if (bgType === 'color') {
      var c = colorOf(pick(st, 'global_background_color'));
      if (c) css.push('background-color:' + c);
    } else if (bgType === 'gradient') {
      var g = pick(st, 'global_background_gradient');
      if (g && g.color && g.color2) {
        css.push('background-image:linear-gradient(' + (g.deg || 45) + 'deg,' + g.color + ',' + g.color2 + ')');
      }
    } else if (bgType === 'image') {
      var img = pick(st, 'global_background_image');
      if (img && img.src) {
        var u = img.src;
        u = /^(https?:)?\/\//.test(u) ? u : '/' + u.replace(/^\.?\//, '');
        css.push('background-image:url(' + u + ')');
        css.push('background-repeat:' + (pick(st, 'global_background_repeat') || 'no-repeat'));
        css.push('background-size:' + (pick(st, 'global_background_size') || 'cover'));
        css.push('background-position:' + (pick(st, 'global_background_position') || '50% 50%'));
      }
    }

    var fg = colorOf(pick(st, 'global_text_color')) || colorOf(pick(st, 'title_color'));
    if (fg) css.push('color:' + fg);
    var lc = colorOf(pick(st, 'global_link_color'));
    if (lc) css.push('--fb-link:' + lc);

    var rad = xl(pick(st, 'global_border_radius'));
    if (rad && String(rad) !== '0') css.push('border-radius:' + (/[a-z%]/.test(String(rad)) ? rad : rad + 'px'));
    if (on(pick(st, 'global_user_border'))) {
      var bw = xl(pick(st, 'global_border_width')) || '1px';
      var bc = colorOf(pick(st, 'global_border_color')) || '#000';
      css.push('border:' + bw + ' ' + (pick(st, 'global_boder_style') || 'solid') + ' ' + bc);
    }
    var sh = String(pick(st, 'global_boxshadow') || '');
    if (sh && !/^0+ ?0+ ?0+ ?0+ ?#?\w*$/.test(sh)) css.push('box-shadow:' + sh);

    return css.join(';');
  }

  function withVisual(a, inner, rep) {
    if (!inner) return '';
    var st = S(a);
    var style = visualStyle(st, rep);
    if (!style) return inner;
    return '<div class="fb-addon" style="' + style + '">' + inner + '</div>';
  }

  /* ------------------------------------------------------------- аддоны */

  function hiddenCls(st) {
    var cls = [];
    ['xl', 'lg', 'md', 'sm', 'xs'].forEach(function (bp) {
      if (on(st['hidden_' + bp])) cls.push('fb-hide-' + bp);
    });
    return cls;
  }

  function alignCls(st) {
    var a = st.alignment;
    if (!a) return '';
    if (typeof a === 'string') {
      var m = /sppb-text-(left|center|right)/.exec(a);
      if (m) return 'fb-' + m[1];
      if (/^(left|center|right)$/.test(a)) return 'fb-' + a;
      return '';
    }
    var v = xl(a);
    return v ? 'fb-' + v : '';
  }

  function wrapAddon(cls, inner, attrs) {
    if (!inner) return '';
    return '<div' + attr(attrs || {}) + (cls ? ' class="' + cls + '"' : '') + '>' + inner + '</div>';
  }

  function renderHeading(a, ctx) {
    var st = S(a);
    var ls = st.legacy_source && st.legacy_source.settings ? st.legacy_source.settings : {};
    var tag = /^(h[1-6]|p|div|span)$/.test(String(st.tag)) ? st.tag : (st.heading_selector && /^(h[1-6])$/.test(st.heading_selector) ? st.heading_selector : 'h2');
    var body = cleanInner(st.text || st.title || '', ctx.rep);
    if (!txt(body)) return '';
    var cls = ['fb-h', alignCls(st)].concat(hiddenCls(st)).filter(Boolean).join(' ');

    var css = typoStyle(st.typography && Object.keys(st.typography).length ? st.typography : ls.heading_typography);
    var sh = shadowCss(ls.title_text_shadow || st.title_text_shadow);
    if (sh) css.push(sh);
    var tColor = colorOf(pick(st, 'title_color')) || colorOf(pick(st, 'global_text_color'));
    if (tColor) css.push('color:' + tColor);

    var href = headingLink(st.link, ctx.rep);
    var inner = href ? '<a href="' + esc(href) + '">' + body + '</a>' : body;
    return '<' + tag + ' class="' + cls + '"' + (css.length ? ' style="' + css.join(';') + '"' : '') + '>' + inner + '</' + tag + '>';
  }

  function renderText(a, ctx) {
    var st = S(a);
    var body = cleanInner(st.text || '', ctx.rep);
    if (!txt(body)) return '';
    var cls = ['fb-text', alignCls(st)].concat(hiddenCls(st)).filter(Boolean).join(' ');
    var css = typoStyle(st.typography);
    return '<div class="' + cls + '"' + (css.length ? ' style="' + css.join(';') + '"' : '') + '>' + body + '</div>';
  }

  function renderImage(a, ctx) {
    var st = S(a);
    var img = st.image || {};
    var src = img.src || '';
    if (!src) return '';
    src = /^(https?:)?\/\//.test(src) || src.charAt(0) === '/' ? src : '/' + src.replace(/^\.?\//, '');
    var w = xl(st.width).replace(/[^\d.]/g, '');
    var style = w ? ' style="max-width:' + w + 'px"' : '';
    var cls = ['fb-img', alignCls(st)].concat(hiddenCls(st)).filter(Boolean).join(' ');
    var alt = st.alt && st.alt !== 'Image' ? st.alt : '';
    return '<figure class="' + cls + '"><img src="' + esc(src) + '" alt="' + esc(alt) + '"' +
      (img.width ? ' width="' + Number(img.width) + '"' : '') +
      (img.height ? ' height="' + Number(img.height) + '"' : '') +
      (w ? style : '') + ' loading="lazy"></figure>';
  }

  function renderTable(a, ctx) {
    var st = S(a);
    var head = Array.isArray(st.sp_table_advanced_item) ? st.sp_table_advanced_item : [];
    var body = Array.isArray(st.table_advanced_item) ? st.table_advanced_item : [];
    if (!head.length && !body.length) return '';

    function cellHtml(cell, tag) {
      var inner = cell && Array.isArray(cell.content) ? cell.content : [];
      var html = inner.map(function (b) {
        var bs = S(b);
        return cleanInner(bs.text || '', ctx.rep);
      }).join(' ');
      var side = '';
      var firstSt = inner.length ? S(inner[0]) : {};
      if (firstSt.alignment) {
        var al = alignCls(firstSt);
        if (al && tag === 'td') side = ' class="' + al + '"';
      }
      return '<' + tag + side + '>' + (html || esc(txt(cell && cell.title))) + '</' + tag + '>';
    }

    var parts = ['<div class="fb-table-wrap"><table class="fb-table">'];
    if (head.length && !on(st.turn_off_heading)) {
      parts.push('<thead><tr>');
      head.forEach(function (c) { parts.push(cellHtml(c, 'th')); });
      parts.push('</tr></thead>');
    }
    if (body.length) {
      parts.push('<tbody>');
      body.forEach(function (row) {
        var cells = row && Array.isArray(row.table_advanced_item) ? row.table_advanced_item : [];
        parts.push('<tr>' + cells.map(function (c) { return cellHtml(c, 'td'); }).join('') + '</tr>');
      });
      parts.push('</tbody>');
    }
    parts.push('</table></div>');

    var cls = ['fb-table-block'].concat(hiddenCls(st)).join(' ');
    return '<div class="' + cls + '">' + parts.join('') + '</div>';
  }

  function renderAccordion(a, ctx) {
    var st = S(a);
    var items = Array.isArray(st.sp_accordion_item) ? st.sp_accordion_item : [];
    if (!items.length) return '';
    var openFirst = /show|1|true|open/i.test(String(st.openitem || ''));
    var out = ['<div class="fb-acc"' + attr({ 'data-fb-acc': '', 'data-open': openFirst ? 'first' : '' }) + '>'];
    items.forEach(function (it, i) {
      var title = txt(it.title) || 'Пункт ' + (i + 1);
      var open = openFirst && i === 0;
      var body = nested(it, ctx);
      out.push('<div class="fb-acc-item">');
      out.push('<button type="button" class="fb-acc-head" aria-expanded="' + (open ? 'true' : 'false') + '">' +
        '<span class="fb-acc-title">' + esc(title) + '</span><span class="fb-acc-carets" aria-hidden="true"></span></button>');
      out.push('<div class="fb-acc-body"' + (open ? '' : ' hidden') + '>' + body + '</div>');
      out.push('</div>');
    });
    out.push('</div>');
    return out.join('');
  }

  function renderTab(a, ctx) {
    var st = S(a);
    var items = Array.isArray(st.sp_tab_item) ? st.sp_tab_item : [];
    if (!items.length) return '';
    var out = ['<div class="fb-tabs" data-fb-tabs>', '<div class="fb-tabnav" role="tablist">'];
    items.forEach(function (it, i) {
      out.push('<button type="button" role="tab" class="fb-tab" aria-selected="' + (i === 0 ? 'true' : 'false') + '"' +
        ' data-fb-tab="' + i + '">' + esc(txt(it.title) || 'Вкладка ' + (i + 1)) + '</button>');
    });
    out.push('</div><div class="fb-tabpanes">');
    items.forEach(function (it, i) {
      out.push('<div class="fb-tabpane" role="tabpanel" data-fb-pane="' + i + '"' + (i === 0 ? '' : ' hidden') + '>' +
        nested(it, ctx) + '</div>');
    });
    out.push('</div></div>');
    return out.join('');
  }

  function renderBox(a, ctx) {
    var inner = nested(a, ctx);
    var st = S(a);
    if (!inner.trim()) {
      var sp = sanBox(xl(st.margin));
      return sp ? '<div class="fb-spacer" style="margin:' + sp + '" aria-hidden="true"></div>' : '';
    }
    var cls = ['fb-box'].concat(hiddenCls(st)).join(' ');
    var style = [];
    var pad = xl(st.padding), mar = xl(st.margin);
    if (pad) style.push('padding:' + pad);
    if (mar) style.push('margin:' + mar);
    return '<div class="' + cls + '"' + (style.length ? ' style="' + style.join(';') + '"' : '') + '>' + inner + '</div>';
  }

  // вложенные строки аддона (аккордеон, вкладки, div) — по id из item.content
  function nested(item, ctx) {
    var refs = (item && Array.isArray(item.content)) ? item.content : [];
    var out = [];
    refs.forEach(function (r) {
      var sec = r && ctx.byId[r.id];
      if (sec) out.push(renderSection(sec, ctx));
    });
    // на всякий случай: строки с parent_addon === id аддона
    if (!out.length && item && item.id) {
      ctx.sections.forEach(function (s) {
        if (s.parent_addon === item.id) out.push(renderSection(s, ctx));
      });
    }
    return out.join('\n');
  }

  // «Raw HTML» — единственный аддон, который на старом сайте писали руками.
  // Пропускаем как есть (почистив от мусора), но считаем скрипты и стили:
  // скрипты в статьях Joomla всё равно вырежет фильтр, а стили место в custom.css.
  function renderRaw(a, ctx) {
    var st = S(a);
    var html = cleanInner(st.html || '', ctx.rep);
    if (!html) return '';
    var scripts = (html.match(/<script\b/gi) || []).length;
    var styles = (html.match(/<style\b/gi) || []).length;
    if (scripts) ctx.rep.notes.push('В «Raw HTML» найдено скриптов: ' + scripts + ' — в статьях Joomla они не сохранятся, переносите в шаблон.');
    if (styles) ctx.rep.notes.push('В «Raw HTML» найдено блоков <style>: ' + styles + ' — их место в custom.css, а не в статье.');
    html = html.replace(/<script\b[\s\S]*?<\/script>/gi, '').replace(/<style\b[\s\S]*?<\/style>/gi, '');
    return '<div class="fb-raw">' + html + '</div>';
  }

  function renderDivider(a, ctx) {
    var st = S(a);
    return '<hr class="fb-divider"' + (st.class ? ' class="fb-divider ' + esc(st.class) + '"' : '') + '>';
  }

  function renderButton(a, ctx) {
    var st = S(a);
    var label = txt(st.text || st.title || '');
    if (!label) return '';
    var url = (st.url && (st.url.url || st.url)) || st.link || '';
    if (url && typeof url === 'object') url = url.url || '';
    if (url && !/^(https?:|\/|#|mailto:)/.test(url)) url = '/' + url;
    return '<p class="fb-btn-row"><a class="fb-btn" href="' + esc(url || '#') + '">' + esc(label) + '</a></p>';
  }

  // «иконочный» блок SPPB: иконка отбрасывается, остаётся заголовок + текст
  function renderFeature(a, ctx) {
    var st = S(a);
    var out = [];
    if (st.title) {
      var tag = /^(h[1-6])$/.test(String(st.heading_selector)) ? st.heading_selector : 'h3';
      out.push('<' + tag + ' class="fb-h">' + cleanInner(st.title, ctx.rep) + '</' + tag + '>');
    }
    var body = cleanInner(st.text || '', ctx.rep);
    if (txt(body)) out.push('<div class="fb-text">' + body + '</div>');
    if (st.icon_name) ctx.rep.notes.push('Иконки конструктора (' + st.icon_name + ') не переносятся — их нет в проекте.');
    return out.join('');
  }

  // ссылка на вложенную строку внутри колонки
  function renderRowRef(a, ctx) {
    var sec = ctx.byId[a.id];
    return sec ? renderSection(sec, ctx) : '';
  }

  var RENDER = {
    'el-heading': renderHeading,
    'heading': renderHeading,
    'el-text': renderText,
    'text': renderText,          // старый SPPB 3/5
    'text_block': renderText,
    'el-image': renderImage,
    'image': renderImage,
    'table_advanced': renderTable,
    'accordion': renderAccordion,
    'tab': renderTab,
    'div': renderBox,
    'raw_html': renderRaw,
    'divider': renderDivider,
    'button': renderButton,
    'feature': renderFeature,
    'row': renderRowRef,
    'nested_row': renderRowRef,
    'empty_space': function () { return ''; }
  };

  var NOT_PORTABLE = {
    articles: 'лента материалов (выводит статьи Joomla) — в чистом HTML не переносится, соберите список вручную',
    module: 'вывод модуля Joomla — переносите модулем шаблона, не разметкой',
    form: 'форма',
    navigation: 'панель навигации стаорого сайта — соберите меню проекта'
  };

  function renderAddon(a, ctx) {
    var name = a.name || a.type || '?';
    if (NOT_PORTABLE[name]) {
      ctx.rep.notes.push('Аддон «' + name + '»: ' + NOT_PORTABLE[name] + '.');
      ctx.rep.addons[name] = (ctx.rep.addons[name] || 0) + 1;
      ctx.rep.unknown[name] = (ctx.rep.unknown[name] || 0) + 1;
      return '<!-- аддон «' + esc(name) + '» не переносится: ' + esc(NOT_PORTABLE[name]) + ' -->';
    }
    var fn = RENDER[name];
    ctx.rep.addons[name] = (ctx.rep.addons[name] || 0) + 1;
    if (!fn) {
      ctx.rep.unknown[name] = (ctx.rep.unknown[name] || 0) + 1;
      var guess = cleanInner(S(a).text || S(a).title || '', ctx.rep);
      return guess ? '<div class="fb-unknown">' + guess + '</div>' : '<!-- не распознан аддон: ' + esc(String(name)) + ' -->';
    }
    return withVisual(a, fn(a, ctx), ctx.rep);
  }

  function renderColumn(col, ctx, idx, widthPct, colsTotal) {
    var st = S(col);
    var cls = ['fb-col', 'fb-col-' + Math.round(widthPct)];
    var extra = (col.class_name || '').split(/\s+/).filter(function (c) {
      return c && c !== 'row-column' && !/^sppb-/.test(c);
    });
    // col-md-6 из старой вёрстки дублирует расчётную ширину — не тащим
    extra = extra.filter(function (c) { return !/^col-(xs|sm|md|lg|xl)-/.test(c); });
    cls = cls.concat(extra).concat(hiddenCls(st));
    var style = [];
    style.push('--fb-w:' + widthPct + '%');
    var pad = sanBox(xl(st.padding));
    if (pad && pad !== '5px 5px 5px 5px') style.push('padding:' + pad);
    var labels = 'Колонка ' + (idx + 1) + ' из ' + colsTotal + ' · ' + widthPct + '%';
    return '<div class="' + cls.join(' ') + '" data-fb-label="' + esc(labels) + '"' +
      ' style="' + style.join(';') + '">' +
      (col.addons || []).map(function (a) { return renderAddon(a, ctx); }).filter(Boolean).join('\n') +
      '</div>';
  }

  function renderSection(sec, ctx) {
    var st = S(sec);
    var cols = Array.isArray(sec.columns) ? sec.columns : [];
    if (!cols.length) {
      // строка-обёртка без колонок (бывает у пустых div-контейнеров)
      var inner = (sec.addons || []).map(function (a) { return renderAddon(a, ctx); }).join('\n');
      return inner;
    }
    var widths = parseLayout(sec.layout, cols.length);
    var cls = ['fb-row'];
    var style = [];
    var pad = xl(st.padding) || (typeof st.padding === 'string' ? st.padding : '');
    if (pad) {
      pad = sanBox(pad);
      if (pad) style.push('padding:' + pad);
    }
    var mar = xl(st.margin);
    if (mar && !isZeroBox(mar)) style.push('margin:' + mar.replace(/\s+/g, ' '));
    if (st.fullscreen === 'full' || st.fullscreen === 1) cls.push('fb-row--full');
    if (st.no_gutter === 1 || st.no_gutter === '1') cls.push('fb-row--nogutter');
    if (on(st.columns_align_center)) cls.push('fb-row--vcenter');

    var bgType = st.background_type;
    if (bgType === 'color' && st.background_color) style.push('background-color:' + st.background_color);
    else if (bgType === 'color' && st.background) style.push('background-color:' + st.background);
    if (bgType === 'image' && st.background_image && st.background_image.src) {
      var u = st.background_image.src;
      u = /^(https?:)?\/\//.test(u) ? u : '/' + u.replace(/^\.?\//, '');
      style.push('background-image:url(' + u + ')');
      style.push('background-size:' + (st.background_size || 'cover'));
      style.push('background-repeat:' + (st.background_repeat || 'no-repeat'));
      if (st.background_position) style.push('background-position:' + st.background_position);
    }
    var extra = (st.class || '').split(/\s+/).filter(Boolean);
    cls = cls.concat(extra, hiddenCls(st));

    var colsHtml = cols.map(function (c, i) {
      return renderColumn(c, ctx, i, widths[i] != null ? widths[i] : widths[0], cols.length);
    }).join('\n');

    return '<section class="' + cls.join(' ') + '"' + (style.length ? ' style="' + style.join(';') + '"' : '') + '>' +
      '<div class="fb-row-in">\n' + colsHtml + '\n</div></section>';
  }

  /* ------------------------------------------------------------------ API */

  function normalizeInput(raw) {
    if (typeof raw === 'object' && raw !== null) return raw;
    var s = String(raw == null ? '' : raw).trim();
    if (!s) throw new Error('Пусто: вставьте JSON страницы SPPB.');
    // допускаем «обёртку» из базы (json-строка целиком, экранированная)
    if (s.charAt(0) === '"') { try { s = JSON.parse(s); } catch (e) {} }
    var start = s.search(/[\[{]/);
    if (start < 0) throw new Error('Не вижу JSON: ни {, ни [.');
    var tail = s.slice(start);
    try { return JSON.parse(tail); } catch (e) { /* ниже пробуем вырезать массив секций */ }
    var a = tail.indexOf('['), z = tail.lastIndexOf(']');
    if (a >= 0 && z > a) {
      try { return JSON.parse(tail.slice(a, z + 1)); } catch (e2) {}
    }
    throw new Error('JSON не разбирается: ' + e.message);
  }

  function convert(raw, opts) {
    opts = opts || {};
    var data = normalizeInput(raw);
    var sections = Array.isArray(data) ? data :
      (Array.isArray(data.sections) ? data.sections : [data]);

    var rep = {
      sections: 0, columns: 0, addons: {}, unknown: {},
      msppb: 0, mstyle: 0, mlink: 0, mtable: 0, notes: []
    };
    var ctx = {
      sections: sections,
      byId: indexById(sections),
      rep: rep
    };

    var roots = sections.filter(function (s) { return s && !s.parent; });
    var html = roots.map(function (s) { return renderSection(s, ctx); })
      .filter(function (h) { return h && h.trim(); }).join('\n\n');

    // статистика
    roots.forEach(function (s) {
      rep.sections++;
      (s.columns || []).forEach(function (c) { rep.columns++; });
    });

    // одна и та же проблема со страницы не должна повторяться в отчёте трижды
    rep.notes = rep.notes.filter(function (v, i, arr) { return arr.indexOf(v) === i; });

    if (!html) rep.notes.push('На выходе пусто: в JSON нет ни одной секции с содержимым.');

    // диагностика
    var unknownTotal = Object.keys(rep.unknown).reduce(function (a, k) { return a + rep.unknown[k]; }, 0);
    if (unknownTotal) rep.notes.push('Не распознано аддонов: ' + unknownTotal + '. Разметку для них соберите руками.');
    if (rep.msppb) rep.notes.push('Убрано ' + rep.msppb + ' классов sppb-* из текста.');
    if (rep.mtable) rep.notes.push('Таблиц из текста перекрашено в палитру проекта: ' + rep.mtable + ' (авторские цвета сняты).');
    if (/Назад в категорию/i.test(html)) rep.notes.push('В тексте есть блок «Назад в категорию» — у проекта для этого своя кнопка (back-to-category.css), старый заголовок можно убрать.');
    if (rep.mlink) rep.notes.push('Найдено ' + rep.mlink + ' ссылок на старый домен fallout-2d20.ru — их надо перевесить.');
    var oldImg = (html.match(/src="\/images\//g) || []).length;
    if (oldImg) rep.notes.push('Картинки: ' + oldImg + ' шт. — проверьте, что файлы залиты в /images/… нового сайта.');

    var out = { html: html, report: rep };

    if (opts.standalone) {
      out.page = standalone(html, opts.title || 'Проверка вёрстки');
    }
    return out;
  }

  function standalone(fragment, title) {
    return '<!DOCTYPE html>\n<html lang="ru">\n<head>\n<meta charset="utf-8">\n' +
      '<meta name="viewport" content="width=device-width, initial-scale=1">\n' +
      '<title>' + esc(title) + '</title>\n<style>\n' +
      // шрифт и поля — только у автономной страницы-проверки; в .fb-* его нет
      'body{margin:0;background:#fff;color:#000;font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif}\n' +
      '.fb-wrap{max-width:1200px;margin:0 auto;padding:20px 15px}\n' + (standaloneCSS || '') + '\n</style>\n</head>\n<body>\n' +
      '<div class="fb-wrap">\n' + fragment + '\n</div>\n<script>\n' + (standaloneJS || '') + '\n</script>\n</body>\n</html>\n';
  }

  var standaloneCSS = '';
  var standaloneJS = '';

  var api = {
    convert: convert,
    version: '1.0',
    setAssets: function (css, js) { standaloneCSS = css || ''; standaloneJS = js || ''; }
  };

  /* --------------------------------------------------------- запуск из node */
  if (typeof module === 'object' && module.exports && typeof process === 'object' && require.main === module) {
    var fs = require('fs');
    var path = require('path');
    var args = process.argv.slice(2);
    var file = null, outFile = null, isStandalone = false, title = 'Проверка вёрстки';
    for (var i = 0; i < args.length; i++) {
      if (args[i] === '--out' || args[i] === '-o') outFile = args[++i];
      else if (args[i] === '--standalone') isStandalone = true;
      else if (args[i] === '--title') title = args[++i];
      else file = args[i];
    }
    if (file) {
      try {
        var raw = fs.readFileSync(file, 'utf8');
        if (isStandalone) {
          var base = path.join(__dirname);
          var css = fs.existsSync(path.join(base, 'sppb-blocks.css')) ? fs.readFileSync(path.join(base, 'sppb-blocks.css'), 'utf8') : '';
          var js = fs.existsSync(path.join(base, 'sppb-blocks.js')) ? fs.readFileSync(path.join(base, 'sppb-blocks.js'), 'utf8') : '';
          api.setAssets(css, js);
        }
        var res = convert(raw, { standalone: isStandalone, title: title });
        var payload = isStandalone ? res.page : res.html;
        if (outFile) { fs.writeFileSync(outFile, payload, 'utf8'); console.log('записано: ' + outFile); }
        else process.stdout.write(payload + '\n');
        var r = res.report;
        console.error('\n— секций: ' + r.sections + ', колонок: ' + r.columns);
        Object.keys(r.addons).sort().forEach(function (k) {
          console.error('  ' + k + ': ' + r.addons[k] + (r.unknown[k] ? '  ⚠ не распознан' : ''));
        });
        r.notes.forEach(function (n) { console.error('  • ' + n); });
      } catch (e) {
        console.error('Ошибка: ' + e.message);
        process.exit(1);
      }
    } else {
      console.error('Использование: node assets/sppb-convert.js <page.json> [--out frag.html] [--standalone] [--title "..."]');
      process.exit(1);
    }
  }

  return api;
});
