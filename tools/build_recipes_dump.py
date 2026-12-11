# -*- coding: utf-8 -*-
"""
build_recipes_dump.py — свод рецептов крафта из companion-репозитория в один JSON.

Источник данных: <repo>/modules/fallout/data/recipes/*.json
  (ammo, armor, chems, drinks, explosives, food, weapons) + categoryRules.json
Русские названия: <repo>/modules/fallout/i18n/ru-RU/data/**/*.json (у записей есть id и name).

Выход: overrides/recipes-dump.json
  {
    "schema": "f2d20.recipes/v1",
    "source": {...},
    "rules": {...},          // общие числа правил крафта
    "categories": [{key, title_ru, count}],
    "recipes": [{id, category, name_ru, output, materials:[{itemId,name_ru,count}],
                 check:{skill, attribute, complexity, perks:[{id,name_ru,rank}]}}],
    "unresolved_names": [...]   // id, для которых не нашлось русского названия
  }

Запуск: python3 tools/build_recipes_dump.py [--repo /tmp/f2companion]
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CAT_TITLES = {
    'food': 'Еда',
    'drinks': 'Напитки',
    'chems': 'Препараты',
    'explosives': 'Взрывчатка',
    'ammo': 'Боеприпасы',
    'weapons': 'Модификации оружия',
    'armor': 'Модификации брони и одежды',
}

SKILL_RU = {
    'SURVIVAL': 'ВЫЖИВАНИЕ',
    'SCIENCE': 'НАУКА',
    'REPAIR': 'РЕМОНТ',
    'EXPLOSIVES': 'ВЗРЫВЧАТКА',
    'MEDICINE': 'МЕДИЦИНА',
    'SNEAK': 'СКРЫТНОСТЬ',
    'ATHLETICS': 'АТЛЕТИКА',
}


def load_repo(repo):
    """id -> русское имя по всем i18n-файлам ru-RU."""
    names = {}
    base = os.path.join(repo, 'modules/fallout/i18n/ru-RU/data')
    for dirpath, _dirs, files in os.walk(base):
        for fn in files:
            if not fn.endswith('.json'):
                continue
            path = os.path.join(dirpath, fn)
            try:
                data = json.load(open(path, encoding='utf-8'))
            except Exception:
                continue
            items = data if isinstance(data, list) else data.get('items', []) if isinstance(data, dict) else []
            for it in items:
                if isinstance(it, dict) and it.get('id') and it.get('name'):
                    names.setdefault(it['id'], it['name'])
    return names


def load_perk_names(repo):
    path = os.path.join(repo, 'modules/fallout/i18n/ru-RU/data/perks/perks.json')
    out = {}
    data = json.load(open(path, encoding='utf-8'))
    seq = data if isinstance(data, list) else data.get('perks', [])
    for p in seq:
        if isinstance(p, dict) and p.get('id') and p.get('name'):
            out[p['id']] = p['name']
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default='/tmp/f2companion')
    args = ap.parse_args()
    repo = args.repo
    rec_dir = os.path.join(repo, 'modules/fallout/data/recipes')
    if not os.path.isdir(rec_dir):
        sys.exit('нет каталога рецептов: %s' % rec_dir)

    names = load_repo(repo)
    perks = load_perk_names(repo)
    cat_rules = json.load(open(os.path.join(rec_dir, 'categoryRules.json'), encoding='utf-8'))

    categories, recipes, unresolved = [], [], set()
    for key, title in CAT_TITLES.items():
        path = os.path.join(rec_dir, '%s.json' % key)
        if not os.path.exists(path):
            continue
        data = json.load(open(path, encoding='utf-8'))
        categories.append({'key': key, 'title_ru': title, 'count': len(data)})
        for r in data:
            req = r.get('requires') or {}
            mats = []
            for m in r.get('materials') or []:
                nm = names.get(m['itemId'])
                if not nm:
                    unresolved.add(m['itemId'])
                mats.append({'itemId': m['itemId'], 'name_ru': nm, 'count': m.get('count', 1)})
            rname = names.get(r['id'])
            if not rname:
                unresolved.add(r['id'])
            out_qty = r.get('outputQuantity', 1)
            recipes.append({
                'id': r['id'],
                'category': key,
                'name_ru': rname,
                'output': out_qty,
                'materials': mats,
                'check': {
                    'skill': req.get('skill'),
                    'skill_ru': SKILL_RU.get(req.get('skill'), req.get('skill')),
                    'attribute': 'ИНТ',   # книга атрибут не закрепляет, companion берёт INT
                    'complexity': req.get('complexity'),
                    'perks': [{'id': p['perkId'], 'name_ru': perks.get(p['perkId']), 'rank': p.get('rank')}
                              for p in (req.get('perks') or [])],
                },
            })

    doc = {
        'schema': 'f2d20.recipes/v1',
        'source': {
            'companion': 'modules/fallout/data/recipes (rpg-companios/Fallout-2d20-companion)',
            'names': 'modules/fallout/i18n/ru-RU/data',
            'book': 'Основная книга правил RC1.1, стр. 151–173 (загруженный фрагмент — глава РАСХОДНИКИ)',
            'book_status': 'в загруженном фрагменте таблиц рецептов нет — сверка с книгой не выполнена',
        },
        'rules': {
            'attribute': 'ИНТ',
            'attribute_note': 'книга атрибут не закрепляет (воля ГМ); companion по умолчанию ИНТ',
            'time_minutes': 60,
            'time_station_minutes': 20,
            'time_station_categories': ['food', 'drinks'],
            'complication_extra_minutes': 30,
            'station_complication_extra_minutes': 10,
            'fail_burns_materials': cat_rules,
        },
        'categories': categories,
        'recipes': recipes,
        'unresolved_names': sorted(unresolved),
    }
    out_path = os.path.join(ROOT, 'overrides/recipes-dump.json')
    json.dump(doc, open(out_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('рецептов: %d, категорий: %d, без русского названия: %d' %
          (len(recipes), len(categories), len(unresolved)))
    for c in categories:
        print('  %-12s %3d' % (c['key'], c['count']))


if __name__ == '__main__':
    main()
