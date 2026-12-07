# -*- coding: utf-8 -*-
"""
cli.py — командный интерфейс.

  Сборка в статичные файлы (перед отправкой смотрим глазами):
    python -m make_pages build --set x01 --set leatherArmor
    python -m make_pages build --all-power            # все силовые
    python -m make_pages build --all-armor            # все обычные
  -> out/<alias>.html

  Публикация через Joomla API (материалы com_content, НЕ SPPB):
    JOOMLA_SITE=https://<сайт> JOOMLA_TOKEN=<токен> \
        python -m make_pages push --set x01
  Идемпотентно: материал ищется по alias+catid; есть — обновляется
  (--dry — собрать и показать план без отправки).

  Категории — в config.json (categories.armor / categories.power).
  Путь к companion-репозиторию — repo_dir в config.json или env F2D20_REPO.
"""
import argparse
import json
import os
import sys

from .data import (load_config, load_companion, name_maps, load_override,
                   slugify)
from .armor import build_page as armor_page
from .power_armor import build_page as power_page

ARMOR_SETS = ['raiderArmor', 'leatherArmor', 'metalArmor', 'combatArmor',
              'synthArmor', 'vaultSecurityArmor']
POWER_SETS = ['raiderPower', 't45', 't51', 't60', 'x01']


def make_page(D, maps, cfg, set_key):
    ov = load_override(set_key)          # overrides/<set>.json (может отсутствовать)
    if set_key in POWER_SETS:
        return power_page(D, maps, cfg, set_key, ov)
    return armor_page(D, maps, cfg, set_key, ov)


def collect_sets(args):
    if args.set:
        return args.set
    out = []
    if args.all_power:
        out += POWER_SETS
    if args.all_armor:
        out += ARMOR_SETS
    if not out:
        out = ['x01']
    return out


def cmd_build(cfg, sets):
    if getattr(sets, 'weapons', False):
        return build_weapons(cfg)
    D = load_companion(cfg)
    maps = name_maps(D)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_dir = os.path.join(root, 'out')
    os.makedirs(out_dir, exist_ok=True)
    made = []
    for s in collect_sets(sets):
        html, title = make_page(D, maps, cfg, s)
        alias = slugify(title)
        path = os.path.join(out_dir, alias + '.html')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(html)
        made.append((title, alias, path, html, s))
        print('%-28s -> %s (%d КБ)' % (title, path, len(html.encode('utf-8')) // 1024))
    return made


def build_weapons(cfg):
    """Все страницы оружия: out/weapons/<alias>.html + weapons-push.json."""
    from .data import load_companion
    from .weapons import build_all, CAT_ALIAS
    D = load_companion(cfg)
    pages, unmatched, matched_n = build_all(D, cfg)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_dir = os.path.join(root, 'out', 'weapons')
    os.makedirs(out_dir, exist_ok=True)
    manifest = []
    for html, info in pages:
        path = os.path.join(out_dir, info['alias'] + '.html')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(html)
        manifest.append({k: info[k] for k in ('title', 'alias', 'cat_alias',
                                              'image_old', 'image_new')})
    json.dump(manifest, open(os.path.join(out_dir, 'weapons-push.json'), 'w',
                             encoding='utf-8'), ensure_ascii=False, indent=1)
    mism = [{'title': i['title'], 'alias': i['alias'], 'mismatch': i['mismatch']}
            for h, i in pages if i.get('mismatch')]
    json.dump(mism, open(os.path.join(out_dir, 'weapons-mismatch.json'), 'w',
                         encoding='utf-8'), ensure_ascii=False, indent=1)
    imgs = [{'old': i['image_old'], 'new': i['image_new'], 'title': i['title']}
            for h, i in pages if i['image_old']]
    json.dump(imgs, open(os.path.join(out_dir, 'weapons-images.json'), 'w',
                         encoding='utf-8'), ensure_ascii=False, indent=1)
    from .weapons import missing_terms
    mt = missing_terms(pages)
    json.dump(mt, open(os.path.join(out_dir, 'weapons-missing-terms.json'), 'w',
                       encoding='utf-8'), ensure_ascii=False, indent=1)
    print('оружия: %d | сопоставлено с companion: %d | без пары: %d'
          % (len(pages), matched_n, len(unmatched)))
    if unmatched:
        print('  БЕЗ ПАРЫ:', '; '.join(unmatched))
    print('  расхождений цифр: %d -> out/weapons/weapons-mismatch.json' % len(mism))
    print('  картинок к переносу: %d -> out/weapons/weapons-images.json' % len(imgs))
    print('  терминов вне ReReplacer: %d -> weapons-missing-terms.json' % len(mt))
    return pages


def cmd_push(cfg, sets, dry=False):
    if getattr(sets, 'weapons', False):
        only = getattr(sets, 'only', None)
        return push_weapons(cfg, dry,
                            only=[a.strip() for a in only.split(',')] if only else None)
    from .joomla_api import JoomlaAPI
    site = os.environ.get('JOOMLA_SITE') or cfg.get('site')
    token = os.environ.get('JOOMLA_TOKEN')
    if not site or not token:
        sys.exit('Нужны переменные окружения JOOMLA_SITE и JOOMLA_TOKEN '
                 '(API-токен из профиля пользователя Joomla).')
    made = cmd_build(cfg, sets)
    api = JoomlaAPI(site, token)
    for title, alias, path, html, set_key in made:
        kind = 'power' if set_key in POWER_SETS else 'armor'
        catid = cfg.cat_id(kind)
        if not catid:
            sys.exit('В config.json не указана категория categories.%s' % kind)
        if dry:
            print('[dry] %s -> категория %s' % (title, catid))
            continue
        status, art_id = api.upsert_article(title, alias, html, int(catid))
        print('%s: %s (id %s, категория %s)' % (title, status, art_id, catid))


def push_weapons(cfg, dry=False, only=None):
    """Публикация оружия: категории ищутся на сайте по alias
    (aliase совпадают со старым сайтом), материал — по alias в категории.
    only — список alias для выборочной публикации."""
    from .joomla_api import JoomlaAPI, JoomlaAPIError
    from .weapons import CAT_ALIAS
    site = os.environ.get('JOOMLA_SITE') or cfg.get('site')
    token = os.environ.get('JOOMLA_TOKEN')
    if not site or not token:
        sys.exit('Нужны переменные окружения JOOMLA_SITE и JOOMLA_TOKEN.')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    mf = os.path.join(root, 'out', 'weapons', 'weapons-push.json')
    items = json.load(open(mf, encoding='utf-8'))
    if only:
        items = [x for x in items if x['alias'] in set(only)]
        if not items:
            sys.exit('Ни один alias из --only не найден в weapons-push.json')
    api = JoomlaAPI(site, token)
    cat_ids = {}
    for a in sorted(set(CAT_ALIAS.values())):
        cat = api.find_category(a)
        if cat is None:
            sys.exit('На сайте нет категории с alias "%s" — сначала '
                     'sql/73_weapons_categories.sql' % a)
        cat_ids[a] = int(cat['id'])
        print('категория %s -> id %s' % (a, cat['id']))
    if dry:
        print('[dry] страниц к публикации: %d' % len(items))
        return
    # индекс существующих статей по alias (catid Joomla 5 API не отдаёт,
    # поэтому кандидат обновляем «вслепую» — если он в другой категории,
    # update перенесёт его в нужную; конфликт alias ловится отдельно)
    index = {}
    for a in api.iter_articles():
        at = a['attributes']
        index.setdefault(at.get('alias'), []).append(
            (int(a['id']), at.get('created') or ''))
    print('на сайте статей: %d' % sum(len(v) for v in index.values()))
    RESTORE_FROM = '2026-12-01'   # реставрационные копии (затираем в корзину)
    n_upd = n_new = n_trash = 0
    fails = []
    for it in items:
        alias = it['alias']
        # НЕ использовать 'articletext' при обновлении: PATCH с ним
        # обнуляет текст (Joomla 5 не парсит articletext в PATCH-пути).
        # introtext+fulltext+'sppagebuilder':0 — SPPB перестаёт
        # перехватывать рендер и статья показывает наш HTML.
        # show_title=0 — заголовок рисует наша вёрстка (.page-title),
        # иначе дубли; show_hits=0 — в info-строке остаётся только
        # ссылка на категорию, и она стоит НАД заголовком. Оба параметра
        # per-article: на конкретной странице можно включить обратно
        # (Материал -> Опции -> Показывать заголовок / Просмотры).
        attrs = {'title': it['title'], 'alias': alias,
                 'introtext': open(os.path.join(root, 'out', 'weapons',
                                               alias + '.html'),
                                   encoding='utf-8').read(),
                 'fulltext': '',
                 'attribs': json.dumps({'sppagebuilder': '0',
                                        'show_title': '0',
                                        'show_hits': '0'}),
                 'catid': cat_ids[it['cat_alias']], 'state': 1,
                 'language': '*'}
        cands = sorted(index.get(alias, []), key=lambda x: x[1])
        if not cands:
            api.create_article(attrs)
            n_new += 1
            print('%s: создан (id новый)' % it['title'])
            continue
        done = None
        for cid, created in cands:
            try:
                api.update_article(cid, attrs)
                done = cid
                n_upd += 1
                print('%s: обновлён id=%s (от %s)' % (it['title'], cid, created[:10]))
                break
            except JoomlaAPIError as e:
                if 'same alias' not in str(e):
                    fails.append({'title': it['title'], 'alias': alias,
                                  'id': cid, 'error': str(e)[:200]})
                    break
        if done is None:
            if not fails or fails[-1]['alias'] != alias:
                fails.append({'title': it['title'], 'alias': alias,
                              'id': None,
                              'error': 'все кандидаты дали конфликт alias'})
            continue
        for cid, created in cands:
            if cid != done and created >= RESTORE_FROM:
                try:
                    # смена alias (добавка -old-id) нужна, иначе конфликт
                    # с только что обновлённой статьёй в той же категории
                    api.update_article(cid, {'state': -2,
                                             'alias': '%s-old-%d' % (alias, cid),
                                             'catid': cat_ids[it['cat_alias']]})
                    n_trash += 1
                    print('   дубликат id=%s (от %s) -> корзина' % (cid, created[:10]))
                except JoomlaAPIError as e:
                    print('   дубликат id=%s НЕ убран: %s' % (cid, str(e)[:80]))
    json.dump(fails, open(os.path.join(root, 'out', 'weapons',
                                       'weapons-push-fails.json'), 'w',
                          encoding='utf-8'), ensure_ascii=False, indent=1)
    print('опубликовано: %d из %d (обновлено %d, создано %d, '
          'дубликатов в корзину %d, ошибок %d -> weapons-push-fails.json)'
          % (n_upd + n_new, len(items), n_upd, n_new, n_trash, len(fails)))


def main(argv=None):
    ap = argparse.ArgumentParser(prog='make_pages')
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('build', 'push'):
        p = sub.add_parser(name)
        p.add_argument('--set', action='append', dest='set',
                       help='ключ сета (x01, leatherArmor, t45, ...)')
        p.add_argument('--all-power', action='store_true')
        p.add_argument('--all-armor', action='store_true')
        p.add_argument('--weapons', action='store_true',
                       help='всё оружие (дамп -> наш формат)')
        p.add_argument('--config', default=None)
        if name == 'push':
            p.add_argument('--dry', action='store_true',
                           help='собрать и показать план, не отправлять')
            p.add_argument('--only', default=None,
                           help='опубликовать только эти alias (через запятую)')
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    if args.cmd == 'build':
        cmd_build(cfg, args)
    else:
        cmd_push(cfg, args, dry=args.dry)


if __name__ == '__main__':
    main()
