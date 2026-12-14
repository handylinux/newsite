# -*- coding: utf-8 -*-
"""Самодостаточная превью-страница из настоящих фрагментов introtext.

Собирает out/bestiary/<alias>.html как есть, вставляет site-CSS и картинки
data-URI, оборачивает в минимальный Bootstrap-каркас. Ничего не заливает.

  python3 -m tools.build_bestiary_preview kogot-smerti rejder radtarakan
"""
import base64
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMGS = os.path.join(ROOT, 'assets/img')
HERO = os.path.join(IMGS, 'hero')

BOOTSTRAP_MINI = """
*{box-sizing:border-box}
body{margin:0;background:#f4efe4;font-family:-apple-system,'Segoe UI',Roboto,Arial,sans-serif;color:#241f18}
.catalog{background:#fffef9}
.container{width:100%;max-width:1140px;margin:0 auto;padding:0 12px}
.row{display:flex;flex-wrap:wrap;margin-left:-12px;margin-right:-12px}
[class*="col-"]{padding:0 12px;width:100%}
@media(min-width:992px){.col-lg-6{width:50%}}
.page-title{font-size:22px;line-height:1.2;margin:14px 0 6px}
img{max-width:100%;height:auto}
h3.pv-h{max-width:1140px;margin:26px auto 0;padding:0 12px;font-size:13px;letter-spacing:.08em;color:#7a6a52}
"""


def data_uri(path):
    with open(path, 'rb') as f:
        return 'data:image/webp;base64,' + base64.b64encode(f.read()).decode()


def build(aliases):
    css = open(os.path.join(ROOT, 'assets/bestiary.css'), encoding='utf-8').read()

    parts = ['<!doctype html><html lang="ru"><head><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width,initial-scale=1">',
             '<title>Бестиарий — настоящие карточки</title>',
             '<style>%s\n%s</style></head><body>' % (BOOTSTRAP_MINI, css)]
    for a in aliases:
        with open(os.path.join(ROOT, 'out/bestiary', a + '.html'), encoding='utf-8') as f:
            frag = f.read()
        path = os.path.join(HERO, a + '.webp')
        if os.path.exists(path):
            frag = frag.replace('/images/hero/%s.webp' % a, data_uri(path))
        frag = frag.replace('/images/CD.png', data_uri(os.path.join(IMGS, 'CD.png')))
        with open(os.path.join(ROOT, 'data/bestiary', a + '.json'), encoding='utf-8') as f:
            title = json.load(f)['name']
        parts.append('<h3 class="pv-h">%s · out/bestiary/%s.html</h3>' % (title, a))
        parts.append(frag)
    parts.append('</body></html>')
    html = '\n'.join(parts)
    dst = '/home/user/bestiary-site.html'
    with open(dst, 'w', encoding='utf-8') as f:
        f.write(html)
    print(dst, len(html), 'байт')


if __name__ == '__main__':
    build(sys.argv[1:] or ['kogot-smerti', 'rejder', 'radtarakan'])
