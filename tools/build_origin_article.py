#!/usr/bin/env python3
"""
build_origin_article.py — сборка страницы происхождения из живой статьи Joomla.

Что делает:
  1) тянет статью с сайта (или берёт сохранённое тело из --body);
  2) разбирает SPPB-разметку в структуру: вступление / секции / спойлеры;
  3) рендерит ДВА файла:
       out/origins/<alias>.html   — фрагмент статьи в наших классах (вставлять в Joomla как текст статьи);
       docs/mockups/<alias>.html  — полноценное превью страницы (фон, портрет, catalog.css);
  4) печатает найденные токены {} — их потом вносим в datacache/rereplacer-terms.json.

Запуск:
  python3 tools/build_origin_article.py bos
  python3 tools/build_origin_article.py bos --body /tmp/bos_body.html

Спецификации статей — в ARTICLES ниже. Токены снаряжения задаются вручную
(«wrap»): какие фрагменты текста обернуть в {}, в каком падеже написаны.
"""
import argparse, base64, io, json, os, re, subprocess, sys, html
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SITE = 'https://fallout2d20.na4u.ru'
IMG_CACHE = Path('/tmp/orig-src')

# ---------------------------------------------------------------- спецификации
ARTICLES = {
    'bos': {
        'id': 334,
        'alias': 'posvyashchjonnyj-v-bratstvo-stali',
        'title': 'Посвящённый в Братство Стали',
        'origin': 'Братство Стали',                 # имя в витрине «Происхождения» (для портрета)
        'portrait': 'images/2025/09/05/img_4337.png',
        # заголовки секций, которые рендерим как «О происхождении» (первый абзац уходит в шапку)
        'about_title': 'О происхождении',
        # что оборачивать в {} в комплектах: (индекс комплекта, индекс строки) -> [фрагменты]
        'wrap': {
            (0, 0): ['Форма', 'капюшон Братства'],
            (0, 1): ['Боевой нож'],
            (0, 2): ['Лазерный пистолет', '10-мм пистолет'],
            (0, 3): ['Голографические жетоны Братства'],
            (1, 0): ['Броня и шляпа полевого писца Братства'],
            (1, 1): ['Боевой нож'],
            (1, 2): ['Лазерный пистолет', '10-мм пистолет'],
            (1, 3): ['Голографические жетоны Братства'],
        },
    },
}


# ---------------------------------------------------------------- утилиты
def fetch_body(art_id, alias, catid=27):
    url = '%s/index.php?option=com_content&view=article&id=%d:%s&catid=%d' % (SITE, art_id, alias, catid)
    out = subprocess.run(['curl', '-sS', '-L', '--max-time', '30', url], capture_output=True, text=True)
    s = out.stdout
    i = s.find('<div class="com-content-article__body">')
    if i < 0:
        raise SystemExit('не нашёл тело статьи: %s' % url)
    j = s.find('<div class="com-content-article__pagination', i)
    if j < 0:
        j = s.find('Предыдущий:', i)
    return s[i:j if j > i else len(s)]


def parse_body(raw):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(raw, 'lxml')
    intro, sections, cur = [], [], None
    in_panel = lambda el: el.find_parent('div', class_='sppb-panel-group') is not None

    for el in soup.find_all(['h2', 'h3', 'p', 'ul', 'ol', 'div']):
        if el.name == 'div' and 'sppb-panel-group' not in (el.get('class') or []):
            continue          # прочие div — только обёртки SPPB, их текст берём из p/ul/h
        if el.name == 'div' and 'sppb-panel-group' in (el.get('class') or []):
            items = []
            for panel in el.find_all('div', class_='sppb-panel', recursive=False):
                ttl = panel.find('span', class_='sppb-panel-title')
                body = panel.find('div', class_='sppb-panel-body')
                if not ttl or not body:
                    continue
                adv = draw = ''
                paras = []
                for p in body.find_all('p'):
                    t = re.sub(r'\s+', ' ', p.get_text(' ', strip=True))
                    if not t:
                        continue
                    if re.match(r'(?i)^ПРИЕМУЩЕСТВО', t):
                        adv = re.sub(r'(?i)^ПРИЕМУЩЕСТВО:?\s*', '', t)
                    elif re.match(r'(?i)^НЕДОСТАТОК', t):
                        draw = re.sub(r'(?i)^НЕДОСТАТОК:?\s*', '', t)
                    else:
                        paras.append(t)
                items.append({
                    'title': ttl.get_text(' ', strip=True),
                    'adv': adv, 'draw': draw, 'paras': paras,
                    'list': [re.sub(r'\s+', ' ', li.get_text(' ', strip=True)) for li in body.find_all('li')],
                })
            if sections and sections[-1]['kind'] == 'group':
                sections[-1]['items'].extend(items)
            else:
                sections.append({'kind': 'group', 'items': items})
            continue
        if in_panel(el):
            continue
        if el.name in ('h2', 'h3'):
            cur = {'kind': 'text', 'title': re.sub(r'\s+', ' ', el.get_text(' ', strip=True)), 'paras': [], 'list': []}
            sections.append(cur)
            continue
        if el.name in ('ul', 'ol'):
            if cur is not None:
                cur['list'].extend(re.sub(r'\s+', ' ', li.get_text(' ', strip=True))
                                   for li in el.find_all('li', recursive=False))
            continue
        t = re.sub(r'\s+', ' ', el.get_text(' ', strip=True))
        if t:
            (intro if cur is None else cur['paras']).append(t)
    return {'intro': intro, 'sections': sections}


def wrap_item(text, terms):
    """Оборачивает термины в {} (длинные первыми), не задевая уже обёрнутое и {/CD}."""
    out = text
    for t in sorted(terms, key=len, reverse=True):
        out = re.sub(r'(?<![\w{])' + re.escape(t) + r'(?![\w}])', '{' + t + '}', out, flags=re.I)
    return out


def esc(x):
    return html.escape(x)


def data_uri_file(url_path, max_w, quality=72):
    IMG_CACHE.mkdir(parents=True, exist_ok=True)
    local = IMG_CACHE / os.path.basename(url_path)
    if not local.exists():
        subprocess.run(['curl', '-sS', '-L', '--max-time', '60', '-o', str(local), SITE + '/' + url_path], check=True)
    from PIL import Image
    im = Image.open(local)
    if im.width > max_w:
        im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'WEBP', quality=quality, method=5)
    return 'data:image/webp;base64,' + base64.b64encode(buf.getvalue()).decode()


# ---------------------------------------------------------------- рендер фрагмента
def render_fragment(spec, D):
    """Фрагмент статьи в наших классах — то, что вставляется в Joomla."""
    out = []
    intro = D['intro']
    sections = D['sections']

    # пустой заголовок прямо перед группой спойлеров — это заголовок самой группы,
    # свой не рисуем (иначе «ВЫБЕРИТЕ КОМПЛЕКТ» дублируется)
    cleaned = []
    for idx, s in enumerate(sections):
        nxt_group = idx + 1 < len(sections) and sections[idx + 1]['kind'] == 'group'
        if s['kind'] == 'text' and not s['paras'] and not s['list'] and nxt_group:
            continue
        cleaned.append(s)
    sections = cleaned

    out.append('<h1 class="page-title">%s</h1>' % esc(spec['title']))
    out.append('')
    out.append('<div class="row orig-hero">')
    if intro:
        out.append('  <div class="col-md-6"><p class="descr orig-lead">%s</p></div>' % esc(intro[0]))
    out.append('</div>')

    if len(intro) > 1:
        out.append('')
        out.append('<div class="sec-block"><h3 class="sec">%s</h3><div class="sec-line"></div></div>' % esc(spec['about_title']))
        for p in intro[1:]:
            out.append('<p class="descr">%s</p>' % esc(p))
        out.append('')

    for s in sections:
        if s['kind'] == 'text':
            out.append('<div class="sec-block"><h3 class="sec">%s</h3><div class="sec-line"></div></div>' % esc(s['title']))
            for p in s['paras']:
                out.append('<p class="descr">%s</p>' % esc(p))
            if s['list']:
                out.append('<ul class="orig-list">')
                for li in s['list']:
                    out.append('  <li>%s</li>' % esc(li))
                out.append('</ul>')
            out.append('')
            continue

        # группа спойлеров: либо черты (adv/draw), либо комплекты (список снаряжения)
        is_traits = any(i['adv'] or i['draw'] for i in s['items'])
        if is_traits:
            out.append('<div class="note-block">')
            out.append('  <h3 class="note-title">Черты</h3>')
            out.append('  <div class="atabs-block">')
            for it in s['items']:
                out.append('    <div class="asp">')
                out.append('      <button class="asp-h" type="button">%s<span class="asp-caret">&#9656;</span></button>' % esc(it['title']))
                out.append('      <div class="asp-b"><div class="asp-bi">')
                if it['adv']:
                    out.append('        <p class="descr"><b>ПРИЕМУЩЕСТВО:</b> %s</p>' % esc(it['adv']))
                if it['draw']:
                    out.append('        <p class="descr"%s><b>НЕДОСТАТОК:</b> %s</p>'
                               % (' style="margin-top:10px"' if it['adv'] else '', esc(it['draw'])))
                for p in it['paras']:
                    out.append('        <p class="descr">%s</p>' % esc(p))
                out.append('      </div></div>')
                out.append('    </div>')
            out.append('  </div>')
            out.append('</div>')
            out.append('')
            continue

        # комплекты снаряжения — 2 колонки
        out.append('<div class="sec-block"><h3 class="sec">Выберите комплект снаряжения</h3><div class="sec-line"></div></div>')
        out.append('<div class="row">')
        for li_idx, it in enumerate(s['items']):
            out.append('  <div class="col-md-6">')
            out.append('    <div class="asp">')
            out.append('      <button class="asp-h" type="button">%s<span class="asp-caret">&#9656;</span></button>' % esc(it['title']))
            out.append('      <div class="asp-b"><div class="asp-bi">')
            for p in it['paras']:
                out.append('        <p class="descr">%s</p>' % esc(p))
            if it['list']:
                out.append('        <ul class="load-list">')
                for i_idx, li in enumerate(it['list']):
                    terms = spec['wrap'].get((li_idx, i_idx), [])
                    line = wrap_item(li, terms) if terms else li
                    out.append('          <li>%s</li>' % esc(line))
                out.append('        </ul>')
            out.append('      </div></div>')
            out.append('    </div>')
            out.append('  </div>')
        out.append('</div>')
        out.append('')
    return '\n'.join(out)


def render_preview(spec, D, fragment):
    cat_css = (ROOT / 'assets' / 'catalog.css').read_text(encoding='utf-8')
    cat_js = (ROOT / 'assets' / 'catalog.js').read_text(encoding='utf-8')
    bg = data_uri_file('images/main-background.jpg', 1400, 70)
    portrait = data_uri_file(spec['portrait'], 700, 80)

    # в превью дописываем портрет в шапку
    frag = fragment.replace('<div class="row orig-hero">',
                            '<div class="row orig-hero">\n  <div class="col-md-6 hero-img"><img src="%s" alt="%s"></div>'
                            % (portrait, esc(spec['origin'])), 1)

    extra = '''
body{margin:0;background-image:url("__BG__");background-size:cover;background-attachment:fixed;background-position:center;
  font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;color:#000;font-size:16px;line-height:1.4}
.catalog{max-width:none}
.catalog .container{padding:44px 15px 70px}
.page-title{text-transform:uppercase;letter-spacing:-1.12px;font-size:48px;line-height:1.1;margin:0 0 22px;text-align:left}
.catalog .descr{font-size:16.5px;line-height:1.62}
.catalog .descr + .descr{margin-top:14px}
.orig-hero{align-items:center}
.orig-hero .hero-img img{max-width:100%;max-height:430px;width:auto}
.orig-lead{font-size:17px;line-height:1.65}
.orig-list{margin:0;padding-left:22px}
.orig-list li{margin:0 0 12px;font-size:16px;line-height:1.6}
.orig-list li::marker{color:#c8a41a}
.load-list{margin:12px 0 4px;padding-left:22px}
.load-list li{margin:0 0 9px;font-size:15.5px;line-height:1.55}
.load-list li::marker{color:#c8a41a}
.catalog .note-block .asp .asp-bi p.descr{margin:0}
@media(max-width:767px){
  .catalog .container{padding:24px 15px 46px}
  .page-title{font-size:34px;letter-spacing:-.6px}
  .orig-hero .hero-img img{max-height:320px}
}
'''.replace('__BG__', bg)

    return '''<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s — превью страницы происхождения</title>
<style>
%s
%s
</style></head>
<body>
<div class="catalog origins-article">
  <div class="container">
%s
  </div>
</div>
<script>%s</script>
</body></html>''' % (esc(spec['title']), cat_css, extra, frag, cat_js)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('article', help='ключ из ARTICLES (например: bos)')
    ap.add_argument('--body', help='сохранённое тело статьи (иначе скачать с сайта)')
    args = ap.parse_args()

    if args.article not in ARTICLES:
        raise SystemExit('нет спецификации: %s (есть: %s)' % (args.article, ', '.join(ARTICLES)))
    spec = ARTICLES[args.article]

    raw = Path(args.body).read_text(encoding='utf-8') if args.body else fetch_body(spec['id'], spec['alias'])
    D = parse_body(raw)

    fragment = render_fragment(spec, D)
    preview = render_preview(spec, D, fragment)

    (ROOT / 'out' / 'origins').mkdir(parents=True, exist_ok=True)
    (ROOT / 'docs' / 'mockups').mkdir(parents=True, exist_ok=True)
    fpath = ROOT / 'out' / 'origins' / (spec['alias'] + '.html')
    ppath = ROOT / 'docs' / 'mockups' / (spec['alias'] + '.html')
    fpath.write_text(fragment, encoding='utf-8')
    ppath.write_text(preview, encoding='utf-8')

    toks = []
    for t in re.findall(r'\{[^{}\n]{2,70}\}', re.sub(r'<[^>]+>', '', fragment)):
        if t not in toks:
            toks.append(t)

    print('фрагмент : %s (%d КБ)' % (fpath.relative_to(ROOT), len(fragment) // 1024))
    print('превью   : %s (%d КБ)' % (ppath.relative_to(ROOT), len(preview) // 1024))
    print('секций: %d | спойлеров: %d | токенов: %d'
          % (len(D['sections']), sum(len(s['items']) for s in D['sections'] if s['kind'] == 'group'), len(toks)))
    print('токены:')
    for t in toks:
        print('   ' + t)


if __name__ == '__main__':
    main()
