"""build_site_accurate_preview.py — собрать офлайн-страницу карточки с НАСТОЯЩИМ CSS сайта.

Зачем: локальный preview раньше подмешивал собственный мини-CSS, из-за чего
типографика бестиария выглядела иначе, чем на сайте. Здесь берутся реальные
файлы шаблона (bootstrap.min.css, template.css, custom.css), скачанные в
assets/site/, плюс assets/bestiary.css — и карточки рендерятся ровно так, как
на fallout2d20.na4u.ru.

    python3 -m tools.build_site_accurate_preview kogot-smerti radskorpion
    # → /home/user/bestiary-site-accurate.html

Обновить CSS шаблона:
    ./tools/server.sh get /home/c54016/.../templates/shaper_helixultimate/css/custom.css assets/site/custom.css
"""
import base64, os, sys, pathlib

HERE = pathlib.Path(__file__).resolve().parent.parent
OUT = HERE.parent / 'bestiary-site-accurate.html'
SITE_CSS = ('bootstrap.min.css', 'template.css', 'custom.css')


def uri(p):
    return 'data:image/webp;base64,' + base64.b64encode(pathlib.Path(p).read_bytes()).decode()


def main(aliases):
    parts = [
        '<!doctype html><html lang="ru"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        '<title>Бестиарий — типографика сайта</title>',
    ]
    for f in SITE_CSS:
        parts.append('<style>%s</style>' % (HERE / 'assets' / 'site' / f).read_text(encoding='utf-8', errors='ignore'))
    parts.append('<style>%s</style>' % (HERE / 'assets' / 'bestiary.css').read_text(encoding='utf-8'))
    parts += ['<style>body{margin:0;background:#fff}</style></head><body>',
              '<div class="container"><div class="article-content">']

    cd = HERE / 'assets' / 'img' / 'CD.png'
    cd_uri = uri(cd) if cd.exists() else ''
    for alias in aliases:
        frag = (HERE / 'out' / 'bestiary' / (alias + '.html')).read_text(encoding='utf-8')
        if cd_uri:
            frag = frag.replace('/images/CD.png', cd_uri)
        hero = HERE / 'assets' / 'img' / 'hero' / (alias + '.webp')
        if hero.exists():
            frag = frag.replace('/images/hero/%s.webp' % alias, uri(hero))
        parts.append(frag)
    parts.append('</div></div></body></html>')
    OUT.write_text('\n'.join(parts), encoding='utf-8')
    print('%s — %d карточек, %d байт' % (OUT, len(aliases), OUT.stat().st_size))


if __name__ == '__main__':
    main(sys.argv[1:] or ['kogot-smerti', 'radskorpion'])
