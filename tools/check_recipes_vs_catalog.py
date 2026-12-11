# -*- coding: utf-8 -*-
"""
check_recipes_vs_catalog.py — сверка рецептов (overrides/recipes-dump.json)
с тем, что уже есть в каталоге сайта (datacache/site-articles.json).

Категории рецептов делятся на два типа:
  • предметные (food, drinks, chems, explosives, ammo) — у результата должна быть
    карточка в каталоге (отдельная статья);
  • модификации (weapons, armor) — отдельных статей нет, модификация живёт
    таблицей внутри статьи предмета; проверяем, что её название встречается
    в тексте какой-нибудь статьи.
Выход: datacache/recipes-vs-catalog.json + краткий отчёт в stdout.
"""
import difflib
import json
import os
import re
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ITEM_CATS = {'food', 'drinks', 'chems', 'explosives', 'ammo'}
MOD_CATS = {'weapons', 'armor'}

# Ручные сопоставления: id рецепта companion -> название статьи каталога.
# Нужны там, где companion и книга расходятся в терминах (книга приоритет)
# или где автоподбор похожести ошибается. Проверено глазами по списку статей.
MANUAL_MAP = {
    'chem_stimpak': 'Стимпак',
    'chem_stimpak_diluted': 'Стимпак (разбавленный)',
    'chem_mentats_orange': 'Апельсиновые ментаты',
    'chem_skeeto_spit': 'Слюна скито',
    'chem_fury': 'Ярость',
    'chem_jet_fuel': 'Реактивное топливо',
    'chem_overdrive': 'Перегрузка',
    'chem_psycho_jet': 'Психовинт',
    'chem_ultra_jet': 'Ультравинт',
    'chem_bufftats': 'Бафтаты',
    'chem_rad_x_diluted': 'Рад-Х (разбавленный)',
    'food_mirelurk_cake': 'Кекс из Болотника',
    'food_dog_chops': 'Отбивные из дворняги',
    'food_noodle_bowl': 'Чашка с лапшой',
    'food_grilled_bloatfly': 'ЗАПЕЧЕННЫЙ ДУТЕНЬ',
    'weapon_pulse_mine': 'Импульсная мина',
}
# где автоподбор даёт ложную пару — запрещаем
DENY = {'drink_potato_juice'}  # автоподбор для них запрещён


def norm(s):
    s = unicodedata.normalize('NFKC', s or '').lower().replace('ё', 'е')
    s = re.sub(r'[«»"“”\'’`()\[\].,:;!?—–-]', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def main():
    rec = json.load(open(os.path.join(ROOT, 'overrides/recipes-dump.json'), encoding='utf-8'))
    arts = json.load(open(os.path.join(ROOT, 'datacache/site-articles.json'), encoding='utf-8'))
    by_title = {}
    for a in arts:
        by_title.setdefault(norm(a['title']), a)
    texts = [(a, norm(a.get('text') or '')) for a in arts]

    rows = []
    for r in rec['recipes']:
        nm = norm(r['name_ru'])
        row = {'id': r['id'], 'category': r['category'], 'name_ru': r['name_ru']}
        if r['category'] in ITEM_CATS:
            manual = MANUAL_MAP.get(r['id'])
            a = by_title.get(norm(manual)) if manual else by_title.get(nm)
            if a:
                row['status'] = 'в каталоге'
                row['article_id'] = a['id']
                if manual:
                    row['matched_by'] = 'ручное сопоставление'
                rows.append(row)
                continue
            if a:
                row['status'] = 'в каталоге'
                row['article_id'] = a['id']
            else:
                # Боеприпасов в каталоге нет как раздела — похожесть не ищем,
                # иначе «Патрон .38» цепляется к случайной статье.
                no_fuzzy = r['id'] in DENY or r['category'] == 'ammo'
                best, ratio = None, 0.0
                for a2 in ([] if no_fuzzy else arts):
                    rt = difflib.SequenceMatcher(None, nm, norm(a2['title'])).ratio()
                    if rt > ratio:
                        best, ratio = a2, rt
                if ratio >= 0.75:
                    row['status'] = 'в каталоге (название иное)'
                    row['article_id'] = best['id']
                    row['article_title'] = best['title']
                    row['ratio'] = round(ratio, 2)
                else:
                    row['status'] = 'нет карточки'
                    row['article_id'] = None
                    row['closest_title'] = best['title'] if best else None
                    row['ratio'] = round(ratio, 2)
        else:
            hits = [a['id'] for a, t in texts if nm and nm in t]
            if hits:
                row['status'] = 'в таблицах статей'
                row['article_ids'] = hits[:5]
            else:
                toks = [t for t in nm.split() if len(t) > 2]
                soft = [a['id'] for a, t in texts if toks and all(tk in t for tk in toks)]
                if soft:
                    row['status'] = 'в таблицах статей (по словам)'
                    row['article_ids'] = soft[:5]
                else:
                    row['status'] = 'нет на сайте'
                    row['article_ids'] = []
        rows.append(row)

    stats = {}
    for row in rows:
        k = (row['category'], row['status'])
        stats[k] = stats.get(k, 0) + 1

    out_path = os.path.join(ROOT, 'datacache/recipes-vs-catalog.json')
    json.dump({'schema': 'f2d20.recipes-check/v1', 'rows': rows},
              open(out_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    for (cat, status), n in sorted(stats.items()):
        print('%-12s %-18s %3d' % (cat, status, n))
    miss = [r for r in rows if r['status'] in ('нет карточки', 'нет на сайте')]
    diff = [r for r in rows if 'иное' in r['status'] or 'по словам' in r['status']]
    print('\nназвания расходятся (сопоставлено): %d' % len(diff))
    print('\nвсего рецептов: %d; не найдено в каталоге: %d' % (len(rows), len(miss)))
    os.makedirs(os.path.join(ROOT, 'out'), exist_ok=True)
    with open(os.path.join(ROOT, 'out/recipes-missing.txt'), 'w', encoding='utf-8') as f:
        for r in miss:
            f.write('%-12s %-44s %s\n' % (r['category'], r['name_ru'], r['id']))
    with open(os.path.join(ROOT, 'out/recipes-renamed.txt'), 'w', encoding='utf-8') as f:
        for r in diff:
            f.write('%-12s %-44s -> %-40s %s\n' % (r['category'], r['name_ru'],
                    r.get('article_title') or ', '.join(map(str, r.get('article_ids') or [])), r['id']))
    print('список пропусков: out/recipes-missing.txt')


if __name__ == '__main__':
    main()
