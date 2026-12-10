#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_chems.py — собрать статьи раздела «Препараты» из данных companion.

Источник (данные 1:1, ничего не придумываем):
  datacache/consumables/chems.json          — вес, цена, редкость, длительность,
                                              уровень зависимости, машинные эффекты
  datacache/consumables-ru/chems.json       — русские названия и подписи эффектов
Если рядом есть клон companion-репозитория (`repo_dir` в config.json или
F2D20_REPO), берём файлы оттуда — они первичны, datacache это их снимок.

Разметка — как у «Напитков» и «Еды» (catalog.css): .catalog > .container,
заголовок h2#own-title.page-title, таблица .amod с колонками как в книге.
Картинок в источнике нет — блок .hero-img не выводим.

  python3 tools/build_chems.py     # -> out/chems/<alias>.html + out/chems/manifest.json
"""
import html
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'out' / 'chems'
COLS = ['НАЗВАНИЕ', 'ЭФФЕКТ', 'ДЛИТЕЛЬНОСТЬ', 'ЗАВИСИМОСТЬ', 'ВЕС', 'ЦЕНА', 'РЕДКОСТЬ']
DURATION_RU = {'instant': 'мгновенно', 'brief': 'кратковременно', 'lasting': 'длительно'}


def data_files() -> tuple[Path, Path]:
    """Пути к машинным данным и русским подписям (репозиторий важнее datacache)."""
    repo = None
    cfg = ROOT / 'config.json'
    if cfg.is_file():
        p = Path(json.loads(cfg.read_text(encoding='utf-8')).get('repo_dir', ''))
        if p.is_dir():
            repo = p
    if repo is None:
        p = Path(os.environ.get('F2D20_REPO', '/tmp/f2companion'))
        if p.is_dir():
            repo = p

    if repo:
        a = repo / 'modules/fallout/data/consumables/chems.json'
        b = repo / 'modules/fallout/i18n/ru-RU/data/consumables/chems.json'
        if a.is_file() and b.is_file():
            return a, b

    return ROOT / 'datacache/consumables/chems.json', ROOT / 'datacache/consumables-ru/chems.json'


def slug(item_id: str) -> str:
    return re.sub(r'[^a-z0-9]+', '-', item_id.replace('chem_', '')).strip('-')


def num(v, digits=1) -> str:
    """0.5 → «0,5»; 25.0 → «25»; None → «—»."""
    if v is None:
        return '—'
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = f'{v:.{digits}f}'.rstrip('0').rstrip('.') if isinstance(v, float) else str(v)
    return s.replace('.', ',') if s != '—' else s


def duration(item: dict) -> str:
    return DURATION_RU.get((item.get('positiveEffectDuration') or '').strip(), '—')


def addiction(item: dict, ru: dict) -> str:
    """Подпись из источника («Зависимость: Психо»), иначе уровень, иначе «—»."""
    label = (ru.get('negativeEffectLabel') or '').strip()
    if label and not label.startswith(('itemEffects.', 'itemEffect.')):
        return html.escape(label)
    level = item.get('addictionLevel') or 0
    return f'уровень {level}' if level else '—'


def effect(ru: dict) -> str:
    label = (ru.get('positiveEffectLabel') or '').strip()
    if not label or label.startswith(('itemEffects.', 'itemEffect.')):
        return '—'
    return html.escape(label)


def page(item: dict, ru: dict) -> str:
    title = ru.get('name') or item['id']
    rows = [
        ('НАЗВАНИЕ', html.escape(title)),
        ('ЭФФЕКТ', effect(ru)),
        ('ДЛИТЕЛЬНОСТЬ', duration(item)),
        ('ЗАВИСИМОСТЬ', addiction(item, ru)),
        ('ВЕС', num(item.get('weight'))),
        ('ЦЕНА', num(item.get('cost'))),
        ('РЕДКОСТЬ', num(item.get('rarity'))),
    ]
    head = ''.join(f'<th>{c}</th>' for c in COLS)
    body = ''.join(f'<td data-th="{c}">{v}</td>' for c, v in rows)
    return (
        '<div class="catalog"><div class="container">\n'
        '<div class="row"><div class="col-12"><h2 id="own-title" class="page-title">'
        f'{html.escape(title)}</h2></div></div>\n'
        '<div class="row"><div class="col-12">\n'
        '<div class="tbl-scroll"><table class="amod bt-able"><thead><tr>'
        f'{head}</tr></thead><tbody><tr>{body}</tr></tbody></table></div>\n'
        '</div></div>\n'
        '</div></div>'
    )


def main() -> None:
    data_path, ru_path = data_files()
    data = json.loads(data_path.read_text(encoding='utf-8'))
    ru = {d['id']: d for d in json.loads(ru_path.read_text(encoding='utf-8'))}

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
    print(f'источник: {data_path}')
    print(f'собрано статей: {len(manifest)} → {OUT}')
    for m in manifest:
        print(f"   {m['alias']:<24} {m['title']}")


if __name__ == '__main__':
    main()
