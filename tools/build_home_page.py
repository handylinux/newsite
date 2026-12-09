#!/usr/bin/env python3
"""
build_home_page.py — главная страница: карта разделов в три колонки (4+4+4).

Источник — главная страница старого сайта (fallout-2d20.ru): девять блоков
с перечнями материалов (Что нужно для игры, Основы игры, Основы сражений,
Создание персонажа, Снаряжение, Выживание, Бестиарий, Сценарии и кампании,
Дополнительно).

Каждый блок — колонка Bootstrap (col-md-4): фоновая плашка, поверх название
категории, под ней список с точками. Строка списка — ссылка на существующий
материал меню нового сайта; если материала на новом сайте ещё нет, строка
выводится серым текстом без ссылки (чтобы ничего не терять).

Что делает:
  - out/home/home-fragment.html — фрагмент для вставки в материал Joomla;
  - docs/mockups/home-main.html — самодостаточное превью (стили внутри).

Запуск:
  python3 tools/build_home_page.py
  python3 tools/build_home_page.py --check     # проверить ссылки (curl, 200/404)
"""
import html
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = 'https://fallout2d20.na4u.ru'

# (название блока, [(строка списка, url или None), ...])
# url — существующий материал нового сайта (проверено curl'ом 05.12.2026).
BLOCKS = [
    ('Что нужно для игры', [
        ('Что может потребоваться на игре: кубики, фишки, листы персонажей',
         '/component/content/article/203'),
    ]),
    ('Основы игры', [
        ('Атрибуты S.P.E.C.I.A.L', '/component/content/article/204'),
        ('Как работает Удача', None),
        ('Производные характеристики', None),
        ('Навыки', None),
        ('Тесты навыков', None),
        ('Очки действий', None),
    ]),
    ('Основы сражений', [
        ('Боевые столкновения', None),
        ('Урон и увечья', None),
        ('Лечение', None),
        ('Окружение', None),
    ]),
    ('Создание персонажа', [
        ('Как создать персонажа', None),
        ('Листы персонажей (русская версия)', '/images/Листы_персонажей_2025.pdf'),
    ]),
    ('Снаряжение', [
        ('Оружие', '/oruzhie'),
        ('Стрелковое оружие', '/oruzhie/strelkovoe-oruzhie'),
        ('Энергетическое оружие', '/oruzhie/energooruzhie'),
        ('Тяжёлое оружие', '/oruzhie/tyazhjoloe-oruzhie'),
        ('Оружие ближнего боя', '/oruzhie/oruzhie-blizhnego-boya'),
        ('Метательное оружие', '/oruzhie/metatelnoe-oruzhie'),
        ('Взрывчатка', '/oruzhie/vzryvchatka'),
        ('Атлетическое оружие', '/oruzhie/atleticheskoe-oruzhie'),
        ('Броня', None),
        ('Силовая броня', None),
        ('Расходники', None),
        ('Еда', None),
        ('Книги и журналы', None),
        ('Разное', None),
    ]),
    ('Выживание', [
        ('Остаться в живых', None),
        ('Обыск локаций', None),
        ('Получение снаряжения', None),
        ('Модификация снаряжения', None),
        ('Крафт', None),
        ('Выжить под водой', None),
        ('Управление транспортом', None),
    ]),
    ('Бестиарий', [
        ('Типы NPC', None),
        ('Существа', None),
        ('Персонажи', None),
        ('Животные и насекомые', '/vragi/zhivotnye-i-nasekomye'),
        ('Мутировавшие гуманоиды', None),
        ('Роботы', None),
        ('Супермутанты', '/vragi/supermutanty'),
        ('Синты', None),
        ('Турели', None),
        ('Братство стали', None),
        ('Рейдеры', '/vragi/rejdery'),
        ('Жители пустоши', None),
    ]),
    ('Сценарии и кампании', [
        ('Обзор официальных материалов', '/component/content/article/456'),
        ('Фанатские сценарии', None),
    ]),
    ('Дополнительно', [
        ('Генератор лута', None),
        ('Карточки оружия (английская версия)', None),
        ('Карточки монстров', None),
        ('Полезные дополнения', None),
    ]),
]

CSS = """
.catalog .home-map { --hm-paper:#FFEBCD; --hm-ink:#3b2a16; --hm-gold:#D4AF37; --hm-accent:#b8781f; }
.home-map { font-family: inherit; color: var(--hm-ink, #3b2a16); }
.home-map .hm-row { display: flex; flex-wrap: wrap; gap: 28px; margin: 0; }
.home-map .hm-col { flex: 1 1 calc(33.333% - 19px); min-width: 270px; }
.home-map .hm-panel {
  position: relative; height: 100%; box-sizing: border-box;
  padding: 20px 22px 22px;
  background-color: var(--hm-paper, #FFEBCD);
  background-image:
    radial-gradient(circle at 18% 12%, rgba(255,255,255,.55) 0 38%, transparent 60%),
    radial-gradient(circle at 82% 88%, rgba(212,175,55,.10) 0 42%, transparent 65%),
    url("data:image/svg+xml;charset=utf-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='120' height='120'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2'/%3E%3CfeColorMatrix type='saturate' values='0'/%3E%3C/filter%3E%3Crect width='120' height='120' filter='url(%23n)' opacity='.06'/%3E%3C/svg%3E");
  border: 2px solid var(--hm-gold, #D4AF37);
  border-radius: 6px;
  box-shadow: 8px 8px 0 rgba(200, 120, 40, .28);
}
.home-map .hm-title {
  margin: 0 0 14px; padding: 0 0 9px;
  font-size: 1.02rem; line-height: 1.25; font-weight: 700;
  text-transform: uppercase; letter-spacing: .05em;
  color: #7a4a12;
  border-bottom: 1px solid rgba(212, 175, 55, .75);
}
.home-map .hm-list { list-style: none; margin: 0; padding: 0; }
.home-map .hm-list li { position: relative; margin: 0 0 7px; padding-left: 18px; line-height: 1.35; }
.home-map .hm-list li:last-child { margin-bottom: 0; }
.home-map .hm-list li::before {
  content: ''; position: absolute; left: 2px; top: .5em;
  width: 7px; height: 7px; border-radius: 50%;
  background: var(--hm-accent, #b8781f);
}
.home-map .hm-list a { color: var(--hm-ink, #3b2a16); text-decoration: none; border-bottom: 1px solid rgba(184,120,31,.35); }
.home-map .hm-list a:hover { color: var(--hm-accent, #b8781f); border-bottom-color: currentColor; }
.home-map .hm-list li.hm-empty { color: #8b8175; }
.home-map .hm-list li.hm-empty::before { background: #c9c0b3; }
@media (max-width: 991px) { .home-map .hm-col { flex: 1 1 calc(50% - 14px); } }
@media (max-width: 640px)  { .home-map .hm-col { flex: 1 1 100%; } .home-map .hm-row { gap: 20px; } }
"""


def rows_html():
    out = []
    for i, (title, items) in enumerate(BLOCKS):
        if i % 3 == 0:
            out.append('<div class="row g-4 hm-row">')
        out.append('  <div class="col-12 col-md-4 hm-col">')
        out.append('    <div class="hm-panel">')
        out.append('      <h3 class="hm-title">%s</h3>' % html.escape(title))
        out.append('      <ul class="hm-list">')
        for text, url in items:
            t = html.escape(text)
            if url:
                out.append('        <li><a href="%s">%s</a></li>' % (html.escape(url, quote=True), t))
            else:
                out.append('        <li class="hm-empty">%s</li>' % t)
        out.append('      </ul>')
        out.append('    </div>')
        out.append('  </div>')
        if i % 3 == 2 or i == len(BLOCKS) - 1:
            out.append('</div>')
    return '\n'.join(out)


def fragment():
    return ('<div class="catalog home-map">\n<style>%s</style>\n%s\n</div>\n' % (CSS, rows_html()))


def preview():
    return """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Главная — карта разделов</title>
<style>
  html, body { margin: 0; background: #e9e2d4; }
  body { font-family: 'PT Sans', 'Segoe UI', Roboto, Arial, sans-serif; color: #3b2a16; }
  .page { max-width: 1180px; margin: 0 auto; padding: 40px 20px 64px; }
  .page h1 { margin: 0 0 6px; font-size: 2rem; }
  .page .note { margin: 0 0 28px; color: #6d6357; font-size: .92rem; }
%s
</style>
</head>
<body>
<div class="page">
  <h1>Главная</h1>
  <p class="note">Карта разделов: ссылки ведут на существующие материалы нового сайта, серые строки — материалы, которых ещё нет.</p>
  <div class="catalog home-map">
  %s
  </div>
</div>
</body>
</html>
""" % (CSS, rows_html())


def check():
    urls = sorted({u for _, items in BLOCKS for _, u in items if u})
    bad = []
    for u in urls:
        full = SITE + (u if u.startswith('/') else '/' + u)
        full = full.replace(' ', '%20').replace('Листы_персонажей_2025.pdf', '%D0%9B%D0%B8%D1%81%D1%82%D1%8B_%D0%BF%D0%B5%D1%80%D1%81%D0%BE%D0%BD%D0%B0%D0%B6%D0%B5%D0%B9_2025.pdf')
        code = subprocess.run(['curl', '-s', '-o', '/dev/null', '-w', '%{http_code}', '-m', '25', '-L', full],
                              capture_output=True, text=True).stdout
        print('%s  %s' % (code, u))
        if code != '200':
            bad.append((code, u))
    print('\nвсего ссылок: %d, не открылось: %d' % (len(urls), len(bad)))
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
    links = sum(1 for _, items in BLOCKS for _, u in items if u)
    total = sum(len(items) for _, items in BLOCKS)
    print('фрагмент : %s (%d Б)' % (f1.relative_to(ROOT), len(f1.read_text(encoding='utf-8').encode())))
    print('превью   : %s (%d Б)' % (f2.relative_to(ROOT), len(f2.read_text(encoding='utf-8').encode())))
    print('блоков: %d | строк: %d | со ссылкой: %d | без страницы: %d'
          % (len(BLOCKS), total, links, total - links))


if __name__ == '__main__':
    main()
