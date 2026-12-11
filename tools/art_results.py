#!/usr/bin/env python3
"""
art_results.py — страница «готовый арт»: что уже лежит в images/<раздел>/.

Нужна для одного: увидеть предметы рядом на том же кремовом фоне, что
и страницы сайта, и понять, не разъехался ли стиль между позициями.

  python3 tools/art_results.py      → out/results.html (открывается в превью)
"""
import json
import html
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / 'images'
OUT = ROOT / 'out' / 'results.html'
EXTS = ('.webp', '.png', '.jpg', '.jpeg')

# раздел → файл с названиями позиций (alias → «Нюка-Кола»)
NAMES = {'drinks': ROOT / 'overrides' / 'drinks.json',
         'chems': ROOT / 'overrides' / 'chems.json'}


def esc(x):
    return html.escape(str(x or ''), quote=True)


def load_names(section):
    f = NAMES.get(section)
    out = {}
    if f and f.exists():
        try:
            data = json.loads(f.read_text(encoding='utf-8'))
            for it in data.get('items', []):
                if it.get('alias'):
                    out[it['alias']] = it.get('name') or it['alias']
        except Exception:                                        # noqa: BLE001
            pass
    return out


def main():
    if not IMAGES.exists():
        raise SystemExit('нет папки images/ — сначала art_finalize.py')
    cards, n = [], 0
    for section in sorted(p for p in IMAGES.iterdir() if p.is_dir()):
        files = sorted(f for f in section.iterdir() if f.suffix.lower() in EXTS)
        if not files:
            continue
        names = load_names(section.name)
        rows = []
        for f in files:
            size = f.stat().st_size / 1024
            with Image.open(f) as im:
                w, h = im.size
                alpha = 0.0
                if im.mode == 'RGBA':
                    alpha = im.split()[3].histogram()[0] / (w * h) * 100
            title = names.get(f.stem, f.stem.replace('-', ' '))
            rows.append(
                '<figure><img src="/images/%s/%s" alt="%s" loading="lazy">'
                '<figcaption><b>%s</b><span>/%s/%s · %dx%d · %.0f КБ%s</span>'
                '</figcaption></figure>'
                % (esc(section.name), esc(f.name), esc(title), esc(title),
                   esc(section.name), esc(f.name), w, h, size,
                   (' · фон прозрачный %d%%' % alpha) if alpha else ' · без альфы'))
            n += 1
        cards.append('<h2>%s <span>%d</span></h2><div class="grid">%s</div>'
                     % (esc(section.name), len(files), ''.join(rows)))

    page = """<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Готовый арт</title><style>
*{box-sizing:border-box}
body{margin:0;padding:30px 22px;background:#f7f3ec;color:#1c1c1c;font:14px/1.5 system-ui,sans-serif}
h1{font-size:22px;margin:0 0 2px} p.sub{color:#6b6357;margin:0 0 22px;font-size:12.5px}
a{color:#8a3b12}
h2{font-size:15px;margin:26px 0 10px;text-transform:uppercase;letter-spacing:.05em}
h2 span{color:#a4906f;font-weight:400}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:16px}
figure{margin:0;background:#fffdf9;border:1px solid #e2d9c8;border-radius:8px;
 display:flex;flex-direction:column;align-items:center;padding:10px 10px 8px}
figure img{max-width:100%;max-height:300px;height:auto;display:block;
 background-image:linear-gradient(45deg,#e8e2d6 25%,transparent 25%,transparent 75%,#e8e2d6 75%),
 linear-gradient(45deg,#e8e2d6 25%,transparent 25%,transparent 75%,#e8e2d6 75%);
 background-size:16px 16px;background-position:0 0,8px 8px}
figcaption{font-size:12.5px;text-align:center;margin-top:8px}
figcaption b{display:block}
figcaption span{color:#8b7f6d;font-size:11.5px;word-break:break-all}
</style></head><body>
<h1>Готовый арт</h1>
<p class="sub">Всё, что уже обработано и лежит в <code>images/</code>. Проверка стиля: предметы
рядом на кремовом фоне страниц. <a href="/previews">превью</a></p>
__CARDS__</body></html>"""
    page = page.replace('__CARDS__', ''.join(cards))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page, encoding='utf-8')
    print('готовый арт: %d файл(ов) → %s' % (n, OUT.relative_to(ROOT)))


if __name__ == '__main__':
    main()
