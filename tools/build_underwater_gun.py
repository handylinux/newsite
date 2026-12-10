#!/usr/bin/env python3
"""
build_underwater_gun.py — страница «Подводное ружьё» (weapon_underwater_gun).

Единственное оружие каталога, которого не было ни на старом сайте, ни в миграции:
данные взяты из книги правил (стр. 53) — скан + data/weapon-book/companion
(weapon_underwater_gun: урон 8, вес 8, цена 90, редкость 3, патрон гарпун,
AGI/Тяжёлое, качества: подводное, тихое, двуручное, эффект «Проникающий 2»).
Вёрстка — эталон «Гарпуномёт» (build_weapon_article): 6+6, hstat-таблица,
описание, сноска, секция модификаций.

  python3 tools/build_underwater_gun.py           # → out/podvodnoe-ruzhje.html
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALIAS = 'podvodnoe-ruzhje'
TITLE = 'Подводное ружьё'

HERO = [
    ('ТИП ПАТРОНА', 'Гарпун*'),
    ('ТИП УРОНА', 'Физический'),
    ('УРОН', '8 {/CD}'),
    ('ЭФФЕКТ', '«Проникающий» 2'),
    ('СКОРОСТЬ СТРЕЛЬБЫ', '0'),
    ('ДИСТАНЦИЯ', 'Средняя'),
    ('КАЧЕСТВА', '«Подводное», «Тихое», «Двуручное»'),
    ('ВЕС', '8'),
    ('ЦЕНА', '90'),
    ('РЕДКОСТЬ', '3'),
]

DESCR = ('Пневматическое оружие, разработанное для ВМС США. Конструкция из '
         'коррозионно-стойких материалов обеспечивает эффективное применение '
         'под водой для поражения целей специальными гарпунами.')
NOTE = '* Гарпуны можно подобрать после выстрела.'


def main() -> None:
    rows = ''.join('<tr><th>%s</th><td>%s</td></tr>' % (k, v) for k, v in HERO)
    html = f'''<div class="catalog"><div class="container">
  <!-- Строка 1: 6+6 — заголовок оружия и картинка | таблица характеристик -->
  <div class="row">
    <div class="col-12 col-lg-6 weapon-head">
      <h2 id="own-title" class="page-title">{TITLE}</h2>
      <div class="hero-img"><img alt="{TITLE}" src="/images/hero/{ALIAS}.webp" loading="lazy" decoding="async"></div>
    </div>
    <div class="col-12 col-lg-6"><table class="hstat-table"><tbody>{rows}</tbody></table></div>
  </div>
  <!-- Строка 2: описание + сноска к таблице -->
  <div class="row"><div class="col-12"><p class="descr">{DESCR}</p>
  <p class="descr-note">{NOTE}</p></div></div>
  <!-- Строка модов: модификаций у оружия нет -->
  <div class="row">
    <div class="col-12">
      <div class="sec-block"><h2 class="sec">Поддерживаемые модификации</h2></div>
      <p class="descr sec-empty">Неизвестны.</p>
    </div>
  </div>
</div></div>
'''
    out = ROOT / 'out' / f'{ALIAS}.html'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding='utf-8')
    print(f'{out} — {len(html)} символов')


if __name__ == '__main__':
    main()
