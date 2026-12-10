#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_drinks.py — собрать статьи раздела «Напитки» из данных companion-репозитория.

Источник (единственный, данные 1:1):
  modules/fallout/data/consumables/drinks.json          — вес, цена, редкость, hp, флаги
  modules/fallout/i18n/ru-RU/data/consumables/drinks.json — русские названия и подписи эффектов

Разметка — как у статей раздела «Еда» (catalog.css): .catalog > .container,
заголовок h2.page-title, таблица .amod с колонками как в книге.
Картинок напитков в источнике нет — блок .hero-img не выводим.

Текст эффектов в источнике не переведён (значение вида "itemEffects.drinks.beer"),
поэтому в колонку «ПРОЧИЕ ЭФФЕКТЫ» попадает только то, что реально известно:
готовые подписи («+1 AP», «Зависимость: …») и факт «алкоголь». Ключи в разметку не попадают.

  python3 tools/build_drinks.py            # -> out/drinks/<alias>.html + out/drinks/manifest.json
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'out' / 'drinks'
CATID = None          # заполняется при публикации
CD = '<img class="cd-die" src="/images/CD.png" alt="Боевой Кубик">'
COLS = ['НАЗВАНИЕ', 'ВОСПОЛНЯЕТ ЖИЗНЕЙ', 'ПРОЧИЕ ЭФФЕКТЫ', 'ОБЛУЧЁН?',
        'ВЕС', 'ЦЕНА', 'РЕДКОСТЬ']


def find_repo() -> Path:
    cfg = ROOT / 'config.json'
    if cfg.is_file():
        d = json.loads(cfg.read_text(encoding='utf-8'))
        p = Path(d.get('repo_dir', ''))
        if p and (p / 'modules' / 'fallout' / 'data' / 'consumables' / 'drinks.json').is_file():
            return p
    import os
    p = Path(os.environ.get('F2D20_REPO', '/tmp/f2companion'))
    if (p / 'modules' / 'fallout' / 'data' / 'consumables' / 'drinks.json').is_file():
        return p
    raise SystemExit('не нашёл companion-репозиторий: укажите repo_dir в config.json или F2D20_REPO')


def slug(item_id: str) -> str:
    return re.sub(r'[^a-z0-9]+', '-', item_id.replace('drink_', '')).strip('-')


def num(v, digits=1) -> str:
    """0.5 → «0,5»; 25.0 → «25»; None → «—»."""
    if v is None:
        return '—'
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = f'{v:.{digits}f}'.rstrip('0').rstrip('.') if isinstance(v, float) else str(v)
    return s.replace('.', ',')


def effects(e: dict, r: dict) -> str:
    parts = []
    for key in ('positiveEffectLabel', 'negativeEffectLabel'):
        val = (r.get(key) or '').strip()
        if val:
            parts.append(val)
    eff = (r.get('effectLabel') or '').strip()
    if eff and not eff.startswith(('itemEffects.', 'itemEffect.')):
        parts.append(eff)          # только человекочитаемые подписи, ключи пропускаем
    if e.get('isAlcohol'):
        parts.append('алкоголь')
    # уникализировать, сохранив порядок
    seen, out = set(), []
    for p in parts:
        if p.lower() not in seen:
            seen.add(p.lower())
            out.append(p)
    return '<br>'.join(html.escape(p) for p in out) if out else '—'


def page(item: dict, ru: dict) -> str:
    name = ru.get('name') or item['id']
    t = html.escape(name)
    rows = [
        ('НАЗВАНИЕ', t),
        ('ВОСПОЛНЯЕТ ЖИЗНЕЙ', num(item.get('hpHealed'))),
        ('ПРОЧИЕ ЭФФЕКТЫ', effects(item, ru)),
        ('ОБЛУЧЁН?', '—' if item.get('irradiated') is None else ('да' if item['irradiated'] else 'нет')),
        ('ВЕС', num(item.get('weight'))),
        ('ЦЕНА', num(item.get('cost'))),
        ('РЕДКОСТЬ', num(item.get('rarity'))),
    ]
    head = ''.join(f'<th>{c}</th>' for c in COLS)
    body = ''.join(f'<td data-th="{c}">{v}</td>' for c, v in rows)
    return (
        '<div class="catalog"><div class="container">\n'
        '<div class="row"><div class="col-12"><h2 id="own-title" class="page-title">'
        f'{t}</h2></div></div>\n'
        '<div class="row"><div class="col-12">\n'
        '<div class="tbl-scroll"><table class="amod bt-able"><thead><tr>'
        f'{head}</tr></thead><tbody><tr>{body}</tr></tbody></table></div>\n'
        '</div></div>\n'
        '</div></div>'
    )


def main() -> None:
    repo = find_repo()
    data = json.loads((repo / 'modules/fallout/data/consumables/drinks.json').read_text(encoding='utf-8'))
    i18n = json.loads((repo / 'modules/fallout/i18n/ru-RU/data/consumables/drinks.json').read_text(encoding='utf-8'))
    ru = {d['id']: d for d in i18n}

    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []
    for item in data:
        a = slug(item['id'])
        r = ru.get(item['id'], {})
        frag = page(item, r)
        (OUT / f'{a}.html').write_text(frag, encoding='utf-8')
        manifest.append({'id': item['id'], 'alias': a, 'title': r.get('name') or item['id'],
                         'file': f'{a}.html', 'bytes': len(frag.encode())})
    (OUT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'собрано статей: {len(manifest)} → {OUT}')
    for m in manifest:
        print(f"   {m['alias']:<26} {m['title']}")


if __name__ == '__main__':
    main()
