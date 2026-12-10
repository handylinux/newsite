#!/usr/bin/env python3
"""
build_art_map.py — собрать карту «алиас статьи → файл арта» для импорта картинок оружия.

Источники:
  • art-cache/*.png — арты из fallout-2d20-site/art (75 шт.);
  • data/weapon-book/companion/i18n/ru-RU/data/equipment/weapons/weapons.json — 146 позиций
    (id + русское название); имя арта = id без префикса weapon_/cc_/wl_/fh_, дефисы вместо «_»;
  • datacache/articles-map.json — наши статьи (алиас + заголовок);
  • OVERRIDES — пары, где названия не совпадают буквально (сверены вручную).

Пишет datacache/art-map.json и art-review.csv (что осталось без пары).
  python3 tools/build_art_map.py
"""
from __future__ import annotations

import csv
import json
import os
import re
import unicodedata
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ART_DIR = ROOT / 'art-cache'
WEAPONS_RU = ('https://raw.githubusercontent.com/handylinux/fallout-2d20-site/'
              'arena%2Fa5f04ade-fallout-2d20-site/data/weapon-book/companion/i18n/ru-RU/'
              'data/equipment/weapons/weapons.json')
WEAPON_CATS = {'29', '31', '32', '33', '34', '35', '36', '46'}

# алиас статьи → файл арта (названия в репозитории и на сайте расходятся)
OVERRIDES = {
    'atomajzer-inoplanetyan': 'alien-atomizer.png',
    'blaster-chuzhikh': 'alien-blaster.png',
    'dezintegrator-chuzhogo': 'alien-disintegrator.png',
    'elektrosvarka': 'arc-welder.png',
    'ognemet': 'flamer.png',
    'magnumnomikon': 'magnum-monicon.png',
    'pistolet-pulemyot-tompsona-tommi-gan': 'submachine-gun.png',
    'karabin-gulya': 'ghoul-rifle-2.png',          # «карабин гуля» (второй арт, выбран владельцем)
    'pistolet-gulya': 'ghoul-pistol.png',         # арта не было в ветке — PNG прислан владельцем
    'podvodnoe-ruzhje': 'underwater-gun.png',      # статьи не было на старом сайте — собрана из книги
    # сверено глазами по артам (названия в репозитории и на сайте расходятся)
    'protivopekhotnyj-25-mm-granatomyot-gra': '25mm-grenade-apw.png',
    'samozaryadnaya-vintovka-gra': 'battle-rifle.png',
    'porokhovoj-karabin': 'black-powder-rifle.png',   # blunderbuss.png — это «мушкетон», rifle — «карабин»
    'pistolet-inektor': 'pistol-injector.png',        # на сайте «инъектор», в арте «injector»
    'sten-inektor': 'sten-injector.png',
}

# пояснения к строкам выверки: файл арта → комментарий
NOTES = {
    'ghoul-rifle.png': 'первый вариант арта карабина гуля; выбран ghoul-rifle-2.png',
    'ghoul-rifle-2.png': 'второй вариант арта карабина гуля — выбран владельцем',
}


def norm(s: str) -> str:
    s = unicodedata.normalize('NFKD', s).lower()
    s = re.sub(r'[«»"\'.,:;!?()\-–—]', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def art_name(weapon_id: str) -> str:
    s = re.sub(r'^(weapon_|cc_|wl_|fh_|unarmed_|melee_)', '', weapon_id.lower())
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-') + '.png'


def main() -> None:
    art = {f for f in os.listdir(ART_DIR) if f.lower().endswith('.png')}
    with urllib.request.urlopen(WEAPONS_RU, timeout=60) as r:
        repo = json.loads(r.read().decode('utf-8'))
    ours = [a for a in json.loads((ROOT / 'datacache' / 'articles-map.json').read_text(encoding='utf-8'))
            if a['catid'] in WEAPON_CATS and a['state'] == '1']
    by_title = {norm(a['title']): a for a in ours}

    mapping = {k: v for k, v in OVERRIDES.items() if v in art}
    used = set(mapping.values())
    review = []
    for w in repo:
        f = art_name(w['id'])
        if f not in art or f in used:
            continue
        hit = by_title.get(norm(w['name']))
        if hit and hit['alias'] not in mapping:
            mapping[hit['alias']] = f
            used.add(f)
        else:
            why = NOTES.get(f) or ('алиас уже занят другим артом' if hit
                                   else 'название не совпало — указать алиас')
            review.append({'art': f, 'repo_title': w['name'], 'weapon_id': w['id'],
                           'наш_алиас': '', 'комментарий': why})
    for f in sorted(art):
        if f not in used and not any(r['art'] == f for r in review):
            review.append({'art': f, 'repo_title': '', 'weapon_id': '', 'наш_алиас': '',
                           'комментарий': NOTES.get(f)
                           or 'арт без соответствия в data/weapon-book — подобрать вручную'})

    (ROOT / 'datacache' / 'art-map.json').write_text(json.dumps(
        {'schema': 'f2d20.art-map/v1',
         'comment': 'алиас статьи → файл арта в art/ репозитория fallout-2d20-site',
         'map': dict(sorted(mapping.items()))}, ensure_ascii=False, indent=1), encoding='utf-8')

    with open(ROOT / 'art-review.csv', 'w', encoding='utf-8', newline='') as f:
        wr = csv.DictWriter(f, fieldnames=['art', 'repo_title', 'weapon_id', 'наш_алиас', 'комментарий'])
        wr.writeheader()
        wr.writerows(sorted(review, key=lambda r: r['art']))

    print(f'пар в карте: {len(mapping)} | на выверку: {len(review)} | артов всего: {len(art)}')
    for r in review:
        print('   ', r['art'], '|', r['repo_title'] or '—')


if __name__ == '__main__':
    main()
