#!/usr/bin/env python3
"""
build_home_page.py — главная страница по образцу старого сайта (fallout-2d20.ru).

Что берём со старой главной:
  · девять блоков-разделов, по три в строке (Bootstrap 4+4+4);
  · оформление блока = цветная косая плашка-баннер с картинкой
    /images/2025/04/24/menu-item-bg-*.png, поверх — название категории
    (белый, 19px/600, капсом, тень 1px 3px 5px), под ней список с точками
    (маркеры disc, вложенные — circle, отступ 32px);
  · ссылки — цвет #B15B23 без подчёркивания, обычный текст чёрный;
  · вложенность повторяет старую страницу (Оружие → подкатегории,
    Броня → Силовая броня, Расходники → Еда).

Ссылки ведут на существующие материалы нового сайта. Если материала ещё нет,
строка выводится обычным текстом (как в старом дизайне — чёрным, без ссылки).

Выход:
  out/home/home-fragment.html   — фрагмент для материала Joomla (картинки по /images/…)
  docs/mockups/home-main.html   — самодостаточное превью (баннеры вложены в data-URI)

Запуск:
  python3 tools/build_home_page.py
  python3 tools/build_home_page.py --check   # проверить ссылки (curl → 200/404)
"""
import base64
import html
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = 'https://fallout2d20.na4u.ru'
IMG_DIR = ROOT / 'assets' / 'home'

# старый адрес → материал нового сайта (None — такой страницы пока нет)
LINK_MAP = {
    '/blog/igra': '/component/content/article/203',            # «Что нужно для игры?» (id 203)
    '/blog/atributy-s-p-e-c-i-a-l': '/component/content/article/204',   # «Атрибуты SPECIAL» (id 204)
    '/blog/kak-rabotaet-udacha': None,
    '/sozdanie-personazha': None,
    '/oruzhie': '/oruzhie',
    '/oruzhie/strelkovoe-oruzhie': '/oruzhie/strelkovoe-oruzhie',
    '/oruzhie/energooruzhie': '/oruzhie/energooruzhie',
    '/oruzhie/tyazhjoloe-oruzhie': '/oruzhie/tyazhjoloe-oruzhie',
    '/oruzhie/oruzhie-blizhnego-boya': '/oruzhie/oruzhie-blizhnego-boya',
    '/oruzhie/metatelnoe-oruzhie': '/oruzhie/metatelnoe-oruzhie',
    '/oruzhie/vzryvchatka': '/oruzhie/vzryvchatka',
    '/oruzhie/atleticheskoe-oruzhie': '/oruzhie/atleticheskoe-oruzhie',
    '/bronya': None,
    '/bronya/silovaya-bronya': None,
    '/eda': None,
    '/bestiarij/zhivotnye-i-nasekomye': '/vragi/zhivotnye-i-nasekomye',
    '/bestiarij/supermutanty': '/vragi/supermutanty',
    '/bestiarij/raiders': '/vragi/rejdery',
    '/obzory-ofitsialnykh-stsenariev': '/component/content/article/456',
    '/generator-dobychi': None,
    '/karty-oruzhiya-b': None,
    'https://www.fallout-2d20.ru/images/Листы_персонажей_2025.pdf': '/images/Листы_персонажей_2025.pdf',
}

# блок: (заголовок, картинка баннера, [(текст, старый href или None, [вложенные...])])
BLOCKS = [
    ('Что нужно для игры', 'menu-item-bg-lblue-2.png', [
        ('Что может потребоваться на игре: Кубики, фишки, листы персонажей', '/blog/igra', []),
    ]),
    ('Основы игры', 'menu-item-bg-lblue.png', [
        ('Атрибуты S.P.E.C.I.A.L', '/blog/atributy-s-p-e-c-i-a-l', []),
        ('Как работает Удача.', '/blog/kak-rabotaet-udacha', []),
        ('Производные характеристики', None, []),
        ('Навыки', None, []),
        ('Тесты навыков', None, []),
        ('Очки действий', None, []),
    ]),
    ('Основы сражений', 'menu-item-bg-lblue.png', [
        ('Боевые столкновения', None, []),
        ('Урон и увечья', None, []),
        ('Лечение', None, []),
        ('Окружение', None, []),
    ]),
    ('Создание персонажа', 'menu-item-bg-green.png', [
        ('Как создать персонажа', '/sozdanie-personazha', []),
        ('Листы персонажей (Русская версия)',
         'https://www.fallout-2d20.ru/images/Листы_персонажей_2025.pdf', []),
    ]),
    ('Снаряжение', 'menu-item-bg-green.png', [
        ('Оружие', '/oruzhie', [
            ('Стрелковое оружие', '/oruzhie/strelkovoe-oruzhie', []),
            ('Энергетическое оружие', '/oruzhie/energooruzhie', []),
            ('Тяжелое оружие', '/oruzhie/tyazhjoloe-oruzhie', []),
            ('Оружие ближнего боя', '/oruzhie/oruzhie-blizhnego-boya', []),
            ('Метательное оружие', '/oruzhie/metatelnoe-oruzhie', []),
            ('Взрывчатка', '/oruzhie/vzryvchatka', []),
            ('Атлетическое оружие', '/oruzhie/atleticheskoe-oruzhie', []),
        ]),
        ('Броня', '/bronya', [
            ('Силовая броня', '/bronya/silovaya-bronya', []),
        ]),
        ('Расходники', None, [
            ('Еда', '/eda', []),
        ]),
        ('Книги и журналы', None, []),
        ('Разное', None, []),
    ]),
    ('Выживание', 'menu-item-bg-green.png', [
        ('Остаться в живых', None, []),
        ('Обыск локаций', None, []),
        ('Получение снаряжения', None, []),
        ('Модификация снаряжения', None, []),
        ('Крафт', None, []),
        ('Выжить под водой', None, []),
        ('Управление транспортом', None, []),
    ]),
    ('Бестиарий', 'menu-item-bg-orange2.png', [
        ('Типы NPC', None, []),
        ('Существа', None, []),
        ('Персонажи', None, []),
        ('Животные и Насекомые', '/bestiarij/zhivotnye-i-nasekomye', []),
        ('Мутировавшие гуманоиды', None, []),
        ('Роботы', None, []),
        ('Супермутанты', '/bestiarij/supermutanty', []),
        ('Синты', None, []),
        ('Турели', None, []),
        ('Братство стали', None, []),
        ('Рейдеры', '/bestiarij/raiders', []),
        ('Жители пустоши', None, []),
    ]),
    ('Сценарии и компании', 'menu-item-bg-orange2.png', [
        ('Обзор официальных материалов', '/obzory-ofitsialnykh-stsenariev', []),
        ('Фанатские сценарии', None, []),
    ]),
    ('Дополнительно', 'menu-item-bg-orange2.png', [
        ('Генератор лута', '/generator-dobychi', []),
        ('Карточки оружия (аглийская версия)', '/karty-oruzhiya-b', []),
        ('Карточки монстров', None, []),
        ('Полезные дополнения', None, []),
    ]),
]

CSS = """
.home-map .hm-banner {
  padding: 15px 0;
  background-repeat: no-repeat;
  background-position: 50% 50%;
  background-size: cover;
}
.home-map .hm-banner h2 {
  margin: 0;
  font-size: 19px;
  line-height: 19px;
  font-weight: 600;
  color: #fff;
  text-align: center;
  text-transform: uppercase;
  text-shadow: 1px 3px 5px rgb(72, 72, 72);
}
.home-map .hm-list { margin: 16px 0; padding: 0 0 0 32px; font-size: 16px; line-height: 24px; color: #000; }
.home-map .hm-list ul { margin: 0; padding: 0 0 0 32px; list-style-type: circle; }
.home-map .hm-list a { color: #b15b23; text-decoration: none; }
.home-map .hm-list a:hover { text-decoration: underline; }
/* плашки цветные — как на старом сайте; картинки подставляются ниже */
.home-map .hm-blue   { background-image: url("__BLUE__"); }
.home-map .hm-blue2  { background-image: url("__BLUE2__"); }
.home-map .hm-green  { background-image: url("__GREEN__"); }
.home-map .hm-orange { background-image: url("__ORANGE__"); }
/* сетка: на сайте работает Bootstrap (.row / .col-md-4), в превью — этот фолбэк */
.home-map .hm-row { display: flex; flex-wrap: wrap; margin: 0 -15px 30px; }
.home-map .hm-col { flex: 1 1 33.333%; max-width: 33.333%; padding: 0 15px; box-sizing: border-box; }
@media (max-width: 767px) {
  .home-map .hm-col { flex: 1 1 100%; max-width: 100%; }
}
"""

BANNER_CLASS = {
    'menu-item-bg-lblue.png': 'hm-blue',
    'menu-item-bg-lblue-2.png': 'hm-blue2',
    'menu-item-bg-green.png': 'hm-green',
    'menu-item-bg-orange2.png': 'hm-orange',
}
BANNER_FILE = {
    'menu-item-bg-lblue.png': 'menu-item-bg-lblue.png',
    'menu-item-bg-lblue-2.png': 'menu-item-bg-lblue-2.png',
    'menu-item-bg-green.png': 'menu-item-bg-green.png',
    'menu-item-bg-orange2.png': 'menu-item-bg-orange2.png',
}


def css(with_data_uri=False):
    def ref(fname):
        if with_data_uri:
            data = base64.b64encode((IMG_DIR / fname).read_bytes()).decode()
            return 'data:image/png;base64,' + data
        return '/images/2025/04/24/' + fname
    return (CSS.replace('__BLUE__', ref('menu-item-bg-lblue.png'))
               .replace('__BLUE2__', ref('menu-item-bg-lblue-2.png'))
               .replace('__GREEN__', ref('menu-item-bg-green.png'))
               .replace('__ORANGE__', ref('menu-item-bg-orange2.png')))


def li(items):
    out = []
    for text, href, children in items:
        t = html.escape(text)
        new = LINK_MAP.get(href, href) if href else None
        body = '<a href="%s">%s</a>' % (html.escape(new, quote=True), t) if new else t
        if children:
            body += '\n<ul>\n%s\n</ul>\n' % li(children)
        out.append('<li>%s</li>' % body)
    return '\n'.join(out)


def rows():
    out = []
    for i, (title, banner, items) in enumerate(BLOCKS):
        if i % 3 == 0:
            out.append('<div class="row hm-row">')
        out.append('  <div class="col-12 col-md-4 hm-col">')
        out.append('    <div class="hm-banner %s"><h2>%s</h2></div>'
                   % (BANNER_CLASS[banner], html.escape(title)))
        out.append('    <ul class="hm-list">')
        out.append(li(items))
        out.append('    </ul>')
        out.append('  </div>')
        if i % 3 == 2 or i == len(BLOCKS) - 1:
            out.append('</div>')
    return '\n'.join(out)


def fragment():
    return '<div class="catalog home-map">\n<style>%s</style>\n%s\n</div>\n' % (css(False), rows())


def preview():
    return """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Главная — по образцу старого сайта</title>
<style>
  html, body { margin: 0; background: #ece7dd; }
  body { font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", "Noto Sans", Arial, sans-serif; }
  .page { max-width: 1340px; margin: 0 auto; padding: 32px 15px 60px; }
%s
</style>
</head>
<body>
<div class="page">
<div class="catalog home-map">
%s
</div>
</div>
</body>
</html>
""" % (css(True), rows())


def check():
    urls = set()

    def collect(items):
        for t, h, kids in items:
            u = LINK_MAP.get(h, h)
            if u:
                urls.add(u)
            collect(kids)
    for _, _, items in BLOCKS:
        collect(items)
    bad = []
    for u in sorted(set(urls)):
        full = SITE + (u if u.startswith('/') else '/' + u)
        full = full.replace('Листы_персонажей_2025.pdf',
                            '%D0%9B%D0%B8%D1%81%D1%82%D1%8B_%D0%BF%D0%B5%D1%80%D1%81%D0%BE%D0%BD%D0%B0%D0%B6%D0%B5%D0%B9_2025.pdf')
        code = subprocess.run(['curl', '-s', '-o', '/dev/null', '-w', '%{http_code}', '-m', '25', '-L', full],
                              capture_output=True, text=True).stdout
        print('%s  %s' % (code, u))
        if code != '200':
            bad.append((code, u))
    print('\nссылок: %d, не открылось: %d' % (len(urls), len(bad)))
    return 1 if bad else 0


def main():
    if '--check' in sys.argv:
        raise SystemExit(check())
    (ROOT / 'out' / 'home').mkdir(parents=True, exist_ok=True)
    (ROOT / 'docs' / 'mockups').mkdir(parents=True, exist_ok=True)
    f1 = ROOT / 'out' / 'home' / 'home-fragment.html'
    f2 = ROOT / 'docs' / 'mockups' / 'home-main.html'
    f1.write_text(fragment(), encoding='utf-8')
    f2.write_text(preview(), encoding='utf-8')
    links = 0
    total = 0
    def count(items):
        nonlocal links, total
        for t, h, kids in items:
            total += 1
            if LINK_MAP.get(h, h):
                links += 1
            count(kids)
    for _, _, items in BLOCKS:
        count(items)
    print('фрагмент : %s (%d КБ)' % (f1.relative_to(ROOT), len(f1.read_bytes()) // 1024))
    print('превью   : %s (%d КБ)' % (f2.relative_to(ROOT), len(f2.read_bytes()) // 1024))
    print('блоков: %d | строк: %d | со ссылкой: %d | без страницы: %d'
          % (len(BLOCKS), total, links, total - links))


if __name__ == '__main__':
    main()
