#!/usr/bin/env python3
"""
build_home_page.py — главная страница по образцу старого сайта (fallout-2d20.ru).

Что берём со старой главной:
  · девять блоков-разделов, по три в строке;
  · оформление блока = цветная косая плашка-баннер
    /images/2025/04/24/menu-item-bg-*.png, поверх — название категории
    (белый, 19px/600, капсом, тень 1px 3px 5px), под ней список с точками
    (маркеры disc, вложенные — circle, отступ 32px);
  · вложенность повторяет старую страницу (Оружие → подкатегории,
    Броня → Силовая броня, Расходники → Еда).

Разделение, как договорились: В РАЗМЕТКЕ ТОЛЬКО КЛАССЫ .home-map/.hm-*,
никаких <style> внутри материала. Оформление живёт отдельно —
assets/home-page.css, он же добавляется в custom.css шаблона.

Ссылки по умолчанию НЕ проставляются: пока в меню и категориях не наведён
порядок, пункты идут обычным текстом. Когда порядок будет — запуск с --links
вернёт <a> по карте LINK_MAP (и --check проверит, что все адреса открываются).

Выход:
  out/home/home-fragment.html   — фрагмент для материала (только классы)
  docs/mockups/home-main.html   — самодостаточное превью (CSS внутри, баннеры в data-URI)

Запуск:
  python3 tools/build_home_page.py            # без ссылок (по умолчанию)
  python3 tools/build_home_page.py --links    # со ссылками
  python3 tools/build_home_page.py --check    # проверить ссылки и картинки (curl)
"""
import base64
import html
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = 'https://fallout2d20.na4u.ru'
IMG_DIR = ROOT / 'assets' / 'home'
CSS_FILE = ROOT / 'assets' / 'home-page.css'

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
    """CSS берём из отдельного файла; для превью подменяем баннеры на data-URI."""
    text = CSS_FILE.read_text(encoding='utf-8')
    if not with_data_uri:
        return text

    def ref(m):
        fname = m.group(1)
        path = IMG_DIR / fname
        if not path.exists():
            return m.group(0)
        data = base64.b64encode(path.read_bytes()).decode()
        return 'url("data:image/png;base64,%s")' % data

    return re.sub(r'url\("/images/2025/04/24/([^"]+)"\)', ref, text)


def li(items, with_links=False):
    out = []
    for text, href, children in items:
        t = html.escape(text)
        new = LINK_MAP.get(href, href) if href else None
        body = '<a href="%s">%s</a>' % (html.escape(new, quote=True), t) if (with_links and new) else t
        if children:
            body += '\n<ul>\n%s\n</ul>\n' % li(children, with_links)
        out.append('<li>%s</li>' % body)
    return '\n'.join(out)


def rows(with_links=False):
    out = []
    for i, (title, banner, items) in enumerate(BLOCKS):
        if i % 3 == 0:
            out.append('<div class="row hm-row">')
        out.append('  <div class="col-12 col-md-4 hm-col">')
        out.append('    <div class="hm-banner %s"><h2>%s</h2></div>'
                   % (BANNER_CLASS[banner], html.escape(title)))
        out.append('    <ul class="hm-list">')
        out.append(li(items, with_links))
        out.append('    </ul>')
        out.append('  </div>')
        if i % 3 == 2 or i == len(BLOCKS) - 1:
            out.append('</div>')
    return '\n'.join(out)


def fragment(with_links=False):
    """Материал: только разметка с классами, без <style> и без ссылок (если не --links)."""
    return '<div class="home-map">\n%s\n</div>\n' % rows(with_links)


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
%s
</div>
</body>
</html>
""" % (css(True), fragment())


def check():
    """Проверяем то, что страница реально использует: баннеры и (с --links) ссылки."""
    bad = []

    def head(url):
        code = subprocess.run(['curl', '-s', '-o', '/dev/null', '-w', '%{http_code}', '-m', '25', '-L', url],
                              capture_output=True, text=True).stdout
        print('%s  %s' % (code, url))
        if code != '200':
            bad.append((code, url))

    for fname in sorted(set(BANNER_CLASS)):
        head(SITE + '/images/2025/04/24/' + fname)

    if '--links' in sys.argv:
        urls = set()

        def collect(items):
            for t, h, kids in items:
                u = LINK_MAP.get(h, h)
                if u:
                    urls.add(u)
                collect(kids)
        for _, _, items in BLOCKS:
            collect(items)
        for u in sorted(urls):
            head(SITE + (u if u.startswith('/') else '/' + u))

    print('\nне открылось: %d' % len(bad))
    return 1 if bad else 0


def main():
    if '--check' in sys.argv:
        raise SystemExit(check())

    with_links = '--links' in sys.argv
    (ROOT / 'out' / 'home').mkdir(parents=True, exist_ok=True)
    (ROOT / 'docs' / 'mockups').mkdir(parents=True, exist_ok=True)
    f1 = ROOT / 'out' / 'home' / 'home-fragment.html'
    f2 = ROOT / 'docs' / 'mockups' / 'home-main.html'
    f1.write_text(fragment(with_links), encoding='utf-8')
    f2.write_text(preview(), encoding='utf-8')

    total = 0

    def count(items):
        nonlocal total
        for t, h, kids in items:
            total += 1
            count(kids)
    for _, _, items in BLOCKS:
        count(items)

    frag = f1.read_text(encoding='utf-8')
    print('фрагмент : %s (%.1f КБ) — ссылок: %d, <style>: %d'
          % (f1.relative_to(ROOT), len(f1.read_bytes()) / 1024, frag.count('<a '), frag.count('<style')))
    print('превью   : %s (%.0f КБ)' % (f2.relative_to(ROOT), len(f2.read_bytes()) / 1024))
    print('BANNER-картинок: %d | блоков: %d | строк: %d' % (len(set(BANNER_CLASS)), len(BLOCKS), total))


if __name__ == '__main__':
    main()
