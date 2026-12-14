# -*- coding: utf-8 -*-
"""build_preview.py — прототип карточки бестиария: ОДИН сплошной лист.

Как в книге: не набор отдельных блоков, а единая таблица без зазоров.
Секции идут вплотную, у каждой своя чёрная шапка, число ячеек в строке
разное (7 → 4 → 3 → 4 → 1). В многоклеточных строках цвет чередуется
по ячейкам, в одноклеточных (атаки, особенности, добыча) — по строкам.

Палитра — как у .orig-table на происхождениях: #FFEBCD / #FFCC99, сетка #D4AF37.

  python3 prototypes/bestiary/build_preview.py
"""
import base64
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE = os.path.join(HERE, 'sample.json')
TRAITS = os.path.join(HERE, 'traits.json')
OUT = os.path.join(HERE, 'preview.html')


def data_uri(path):
    if not path or not os.path.exists(path):
        return ''
    ext = os.path.splitext(path)[1].lower()
    mime = {'.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg', '.svg': 'image/svg+xml'}.get(ext, 'application/octet-stream')
    with open(path, 'rb') as f:
        return 'data:%s;base64,%s' % (mime, base64.b64encode(f.read()).decode())


CD = data_uri('/tmp/imgs/cd.png')


def die():
    return ('<img class="cd" src="%s" alt="КД">' % CD) if CD else '<span>КД</span>'


# ── ячейки ───────────────────────────────────────────────────────────────────
def load_traits():
    """Библиотека особенностей: одна запись на всех, подстановка по алиасу существа."""
    try:
        with open(TRAITS, encoding='utf-8') as f:
            return json.load(f)['traits']
    except (OSError, ValueError, KeyError):
        return {}


LIBRARY = load_traits()


def trait_resolve(t, c):
    """Особенность -> (заголовок, текст). {name} = название статьи, {alias} = алиас."""
    if t.get('ref'):
        entry = LIBRARY.get(t['ref'], {})
        title = t.get('title') or entry.get('title', t['ref'])
        text = t.get('text') or entry.get('text', '')
    else:
        title, text = t.get('name', ''), t.get('text', '')
    vars_ = {'name': c['name'], 'alias': c['alias']}
    vars_.update(t.get('vars') or {})
    for k, v in vars_.items():
        text = text.replace('{%s}' % k, v)
    return title, text


def cell(text, cls=''):
    return '<div class="cell %s">%s</div>' % (cls, text)


def head(text):
    return '<div class="cell th">%s</div>' % text


def bar(text):
    return '<div class="cell bar">%s</div>' % text


def sec(n, inner, cls=''):
    return '<div class="sec %s" style="--n:%d">%s</div>' % (cls, n, inner)


def sec_cols(cols, inner, cls=''):
    return '<div class="sec %s" style="--cols:%s">%s</div>' % (cls, cols, inner)


def pairs_section(pairs, n=None):
    """Шапка-подписи (чёрные ячейки) + строка значений с чередованием по ячейкам."""
    n = n or len(pairs)
    labels = ''.join(head(p[0]) for p in pairs)
    values = []
    for i, p in enumerate(pairs):
        note = ''
        if len(p) > 2 and p[2]:
            note = '<small>%s</small>' % p[2]
        val = p[1]
        if isinstance(val, (list, tuple)):          # СУ по локациям: строка на локацию
            body = ''.join('<span class="line"><b>%s</b>%s</span>'
                           % (x['v'], (' <i>(%s)</i>' % x['loc']) if x.get('loc') else '')
                           for x in val)
            shrink = ' v-multi'
        else:
            body = val
            shrink = ' v-sm' if (' ' not in val and len(val) > 6) else ''
        values.append(cell('%s%s' % (body, note),
                           'v z-%s%s' % ('a' if i % 2 == 0 else 'b', shrink)))
    return sec(n, labels + ''.join(values))


# ── секции листа ─────────────────────────────────────────────────────────────
def s_attrs(c):
    return pairs_section(c['attrs'])


def s_skills(c):
    if not c.get('skills'):
        return ''
    rows = [bar('Навыки')]
    for i, sk in enumerate(c['skills']):
        star = '<i class="star">■</i>' if sk.get('tagged') else ''
        # в строке две пары «навык | значение», поэтому тон считается по номеру СТРОКИ
        z = 'z-a' if (i // 2) % 2 == 0 else 'z-b'
        rows.append(cell('%s%s' % (sk['name'], star), '%s sk-n' % z))
        rows.append(cell(sk['value'], 'v %s sk-v' % z))
    note = cell('<i class="star">■</i>&nbsp;отмеченный навык', 'note sk-note')
    if len(c['skills']) % 2:      # нечётное: сноска занимает правую половину последней строки
        rows.append(note)
    else:                          # чётное: под сноску отдельная строка
        rows.append(cell('', 'pad pad--wide'))   # пустая половина — фича
        rows.append(note)
    return sec_cols('minmax(0,1fr) 38px minmax(0,1fr) 38px', ''.join(rows), 'sec--skills')


def s_vitals(c):
    return pairs_section(c['vitals'])


def s_extra(c):
    if not c.get('extra'):
        return ''
    return pairs_section(c['extra'])


def s_resist(c):
    return pairs_section(c['resist'])


def s_attacks(c):
    if not c.get('attacks'):
        return ''
    rows = [bar('Атаки')]
    for i, a in enumerate(c['attacks']):
        tags = ', '.join(t.replace(' ', '&nbsp;') for t in a['tags']) if a.get('tags') else ''
        rows.append(cell(
            '<span class="a-name"><span class="b"></span>%s: %s <b class="zu">ЗУ %s</b></span>'
            '<span class="a-dmg"><b>%s</b> %s %s%s</span>'
            % (a['name'], a['check'], a['zu'], a['dmg'], die(), a['type'],
               (', <span class="tags">%s</span>' % tags) if tags else ''),
            'z-%s' % ('a' if i % 2 == 0 else 'b')))
    return sec(1, ''.join(rows))


def s_traits(c):
    if not c.get('traits'):
        return ''
    rows = [bar('Особенности')]
    for i, t in enumerate(c['traits']):
        title, text = trait_resolve(t, c)
        inner = '<b>%s:</b> %s' % (title, text) if text else '<b>%s</b>' % title
        rows.append(cell('<span class="b"></span>' + inner,
                         'z-%s' % ('a' if i % 2 == 0 else 'b')))
    return sec(1, ''.join(rows))


def s_loot(c):
    if not c.get('loot'):
        return ''
    return sec(1, bar('Добыча') + cell(c['loot'], 'z-a'))


def sheet(c):
    return ('<div class="sheet">%s</div>'
            % ''.join([s_attrs(c), s_skills(c), s_vitals(c), s_extra(c),
                       s_resist(c), s_attacks(c), s_traits(c), s_loot(c)]))


def card(c, idx):
    img = data_uri(c['img'])
    hero = ('<div class="hero"><img src="%s" alt="%s"></div>' % (img, c['name'])) if img \
        else '<div class="hero hero--empty"><span>слот картинки</span></div>'
    p = c['passport']
    parts = [x for x in ('Уровень %s' % p['level'], p['type'], p['rank'],
                         p['xp'] if p['xp'] not in ('', '?', '—') else '') if x]
    return ('''<article class="beast" data-idx="%d">
<h1 class="page-title">%s</h1>
<p class="passport">%s</p>
<div class="grid">
  <div class="cell-hero">%s</div>
  <div class="cell-sheet">%s</div>
</div>
%s
</article>''' % (idx, c['name'], ' · '.join(parts),
                 hero, sheet(c),
                 ('<section class="lore"><p class="descr">%s</p></section>' % c['lore'])
                 if c.get('lore') else ''))


CSS = """
*{box-sizing:border-box}
:root{--zebra-a:#FFEBCD;--zebra-b:#FFCC99;--ink:#111;--accent:#B15B23;
      --muted:#6b6154;--page:#EDE7DA}
html,body{margin:0}
body{background:var(--page);color:#1b1b1b;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;line-height:1.4}

/* ── панель прототипа ───────────────────────────────────────────────────── */
.toolbar{position:sticky;top:0;z-index:9;background:#151515;color:#fff;padding:9px 14px;display:flex;flex-wrap:wrap;gap:12px;align-items:center;font-size:13px}
.tgroup{display:flex;gap:5px;align-items:center}
.tgroup span{color:#9d968a;font-size:11.5px;text-transform:uppercase;letter-spacing:.06em;margin-right:3px}
.btn{background:#2a2a2a;color:#ddd;border:1px solid #3d3d3d;border-radius:4px;padding:4px 9px;font-size:12.5px;cursor:pointer}
.btn.on{background:var(--accent);border-color:var(--accent);color:#fff}
.tread{color:#c9c2b4;font-size:11.5px;margin-left:auto}
.tread b{color:#fff}
.stage{padding:16px 12px 60px;display:flex;justify-content:center}
.frame{container-type:inline-size;width:390px;margin:0 auto;background:#fff;border-radius:14px;box-shadow:0 6px 24px rgba(0,0,0,.18);overflow:hidden;transition:width .18s ease}

/* ── карточка ───────────────────────────────────────────────────────────── */
.beast{padding:14px 14px 20px}
.page-title{margin:0 0 4px;font-size:22px;line-height:1.15;font-weight:700}
.passport{margin:0 0 10px;font-size:12px;color:var(--muted)}
.grid{display:grid;grid-template-columns:1fr 1fr;column-gap:16px;align-items:start}
.cell-hero{grid-column:1}
.cell-sheet{grid-column:2;justify-self:end;width:100%}
.hero img{display:block;width:100%;max-height:280px;object-fit:contain}
.hero--empty{min-height:120px;border:1px dashed #b9ab8c;color:#b9ab8c;display:flex;align-items:center;justify-content:center;font-size:12px}

/* ── ЛИСТ: одна сплошная таблица ────────────────────────────────────────── */
.sheet{display:flex;flex-direction:column;gap:8px}
.sec{display:grid;grid-template-columns:var(--cols,repeat(var(--n,1),minmax(0,1fr)));
     gap:0;border-radius:2px;overflow:hidden}
.cell{background:#FFF9EC;padding:5px 6px;font-size:12px;line-height:1.28;overflow-wrap:anywhere}
.th{background:#000;color:#fff;font-weight:700;font-size:9px;letter-spacing:.03em;text-transform:uppercase;text-align:center;padding:6px 3px}
.th + .th{border-left:1px solid #fff}   /* границы только у чёрных элементов */
.bar{grid-column:1/-1;background:#000;color:#fff;font-weight:700;font-size:10px;letter-spacing:.09em;text-transform:uppercase;padding:6px 9px;text-align:center}
.v{text-align:center;font-weight:400;font-size:13px}
.sec--skills .sk-v{text-align:right;padding-right:9px}
.v small{display:block;font-weight:400;font-size:8.5px;color:var(--muted);margin-top:1px}
.v-sm{font-size:11px;line-height:1.2}
.v-multi{font-weight:400;font-size:10.5px;line-height:1.3;text-align:center;padding:6px 4px}
.v-multi .line{display:block}
.v-multi .line b{font-weight:400}
.v-multi .line i{font-style:normal;color:#5d5548;font-size:9.5px;line-height:1.25}
/* навыки: название слева, значение по центру, границы — чёрные волоски */
.sec--skills .sk-note{grid-column:3/-1;justify-content:flex-start;padding:6px 8px}
.z-a{background:var(--zebra-a)}
.z-b{background:var(--zebra-b)}
.pad{background:#FFF9EC}
.pad--wide{grid-column:1/3}
.note{font-size:10px;color:var(--muted);display:flex;align-items:center}
.star{color:var(--accent);font-style:normal;font-size:9px;margin-left:2px;vertical-align:1px}
.sk-note .star{margin-left:0;margin-right:2px}

/* атаки и особенности — одна запись = одна строка */
.b{display:inline-block;width:6px;height:6px;background:var(--accent);margin-right:6px;vertical-align:1px}
.a-name{display:block;font-weight:700}
.a-dmg{display:block;margin-top:2px}
.a-dmg b{font-size:13.5px}
.zu{background:#000;color:#fff;font-size:10px;font-weight:600;padding:1px 4px;border-radius:2px;white-space:nowrap}
.tags{color:#5d5548}
.cd{height:1.05em;width:auto;vertical-align:-.16em;margin:0 1px}

.lore{margin-top:14px}
.descr{margin:0;font-size:12.5px;line-height:1.5}

/* ── узко: одна колонка ─────────────────────────────────────────────────── */
@container (max-width:599px){
  .grid{grid-template-columns:1fr}
  .cell-hero,.cell-sheet{grid-column:auto}
  .hero img{max-height:250px}
  .hero{margin-bottom:12px}
}

/* ── широко ─────────────────────────────────────────────────────────────── */
@container (min-width:600px){
  .beast{padding:20px 22px 26px}
  .page-title{font-size:30px}
  .grid{column-gap:24px;grid-template-columns:minmax(0,1fr) 430px}
  .cell-sheet{justify-self:stretch}
  .hero img{max-height:360px}
  .cell{padding:6px 9px;font-size:13px}
  .th{font-size:9.5px;padding:7px 4px}
  .bar{font-size:10.5px;padding:7px 11px}
  .v{font-size:13.5px}
  .v-sm{font-size:12.5px}
  .v-multi{font-size:11.5px;padding:7px 5px}
  .v small{font-size:9.5px}
  .a-dmg b{font-size:15px}
  .lore{margin-top:18px}
  .descr{font-size:14px;max-width:96ch}
}
"""

JS = """
const frame = document.getElementById('frame');
function setW(w){ frame.style.width = w + 'px';
  document.querySelectorAll('[data-w]').forEach(b => b.classList.toggle('on', +b.dataset.w === w)); read(); }
function read(){
  const c = document.querySelector('.beast'); if(!c) return;
  const g = s => { const e = c.querySelector(s); return e ? Math.round(e.getBoundingClientRect().height) : 0; };
  const ws = [...c.querySelectorAll('.sec')].map(e => Math.round(e.getBoundingClientRect().width));
  const wmin = Math.min(...ws), wmax = Math.max(...ws);
  document.getElementById('read').innerHTML =
    'карточка <b>' + Math.round(c.getBoundingClientRect().height) + ' px</b>' +
    ' · лист <b>' + g('.sheet') + '</b>' +
    ' · ширина секций <b>' + wmin + '–' + wmax + ' px</b>' + (wmin === wmax ? ' (все ровны)' : ' ⚠');
}
document.querySelectorAll('[data-w]').forEach(b => b.onclick = () => setW(+b.dataset.w));
window.addEventListener('load', read);
window.addEventListener('resize', read);
"""


def main():
    with open(SAMPLE, encoding='utf-8') as f:
        data = json.load(f)
    cards = '\n'.join(card(c, i) for i, c in enumerate(data['creatures']))
    html = '''<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Бестиарий — прототип: один сплошной лист</title>
<style>%s</style></head>
<body>
<div class="toolbar">
  <div class="tgroup"><span>ширина</span>
    <button class="btn" data-w="360">360</button>
    <button class="btn on" data-w="390">390</button>
    <button class="btn" data-w="768">768</button>
    <button class="btn" data-w="1280">1280</button>
  </div>
  <div class="tread" id="read"></div>
</div>
<div class="stage"><div class="frame" id="frame">%s</div></div>
<script>%s</script>
</body></html>''' % (CSS, cards, JS)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(html)
    print('готово:', OUT, '%.1f КБ' % (len(html) / 1024))


if __name__ == '__main__':
    main()
