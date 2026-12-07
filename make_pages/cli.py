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


def cmd_push(cfg, sets, dry=False):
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


def main(argv=None):
    ap = argparse.ArgumentParser(prog='make_pages')
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('build', 'push'):
        p = sub.add_parser(name)
        p.add_argument('--set', action='append', dest='set',
                       help='ключ сета (x01, leatherArmor, t45, ...)')
        p.add_argument('--all-power', action='store_true')
        p.add_argument('--all-armor', action='store_true')
        p.add_argument('--config', default=None)
        if name == 'push':
            p.add_argument('--dry', action='store_true',
                           help='собрать и показать план, не отправлять')
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    if args.cmd == 'build':
        cmd_build(cfg, args)
    else:
        cmd_push(cfg, args, dry=args.dry)


if __name__ == '__main__':
    main()
