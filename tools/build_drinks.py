#!/usr/bin/env python3
"""
build_drinks.py — раздел «Напитки»: страницы 22 позиций в вёрстке 7+4.

Строка 1: col-lg-7 — заголовок и картинка (пока зарезервированное место);
          col-lg-4 — вертикальная таблица характеристик (метка / значение).
Строка 2: col-12 — место под текст (плашка-заглушка, правится в Joomla).

Данные: overrides/drinks.json.
  --refresh  пересобрать его из companion (consumables/drinks.json + i18n/ru-RU
             + тексты эффектов из docs/reference-data/consumables.json).
  --out      собрать фрагменты статей в out/drinks/ и превью
             out/drinks-view/ + out/preview-drinks.html (по умолчанию).
  --push     выложить черновиками на сайт (нужны JOOMLA_SITE/JOOMLA_TOKEN
             либо константы ниже), --publish — сразу опубликовать.

Примеры:
  python3 tools/build_drinks.py --refresh
  python3 tools/build_drinks.py
  python3 tools/build_drinks.py --push             # черновики (state 0)
  python3 tools/build_drinks.py --push --publish   # опубликовать
"""
import argparse
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'overrides' / 'drinks.json'
OUT = ROOT / 'out' / 'drinks'
VIEW = ROOT / 'out' / 'drinks-view'
PREVIEW = ROOT / 'out' / 'preview-drinks.html'

SITE = os.environ.get('JOOMLA_SITE', 'https://fallout2d20.na4u.ru')
TOKEN = os.environ.get('JOOMLA_TOKEN', '')
CAT_ALIAS = 'napitki'
CAT_TITLE = 'Напитки'
CAT_PARENT = 'snaryazhenie'
IMG_BASE = '/images/drinks'

sys.path.insert(0, str(ROOT))
from make_pages.drinks import build_page, rows, LABELS       # noqa: E402


# ------------------------------------------------------------------ данные ---
def _slug(name):
    tbl = {'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e',
           'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'j', 'к': 'k', 'л': 'l', 'м': 'm',
           'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
           'ф': 'f', 'х': 'h', 'ц': 'c', 'ч': 'ch', 'ш': 'sh', 'щ': 'sch',
           'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya'}
    s = ''.join(tbl.get(c, c) for c in (name or '').lower().replace('ё', 'е'))
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def _norm(s):
    s = unicodedata.normalize('NFKC', s or '').lower().replace('ё', 'е')
    return re.sub(r'[^а-яa-z0-9]+', '', s)


def _repo_dir(cfg):
    env = os.environ.get('F2D20_REPO')
    if env:
        return Path(env)
    if cfg.get('repo_dir'):
        return Path(cfg['repo_dir'])
    return None


def refresh():
    """overrides/drinks.json из companion + тексты эффектов."""
    cfg = {}
    if (ROOT / 'config.json').exists():
        cfg = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
    repo = _repo_dir(cfg)
    if not repo or not (repo / 'modules' / 'fallout' / 'data' / 'consumables' / 'drinks.json').exists():
        sys.exit('нет клона companion (config.json → repo_dir или F2D20_REPO)')

    en = json.loads((repo / 'modules/fallout/data/consumables/drinks.json').read_text(encoding='utf-8'))
    ru_path = repo / 'modules/fallout/i18n/ru-RU/data/consumables/drinks.json'
    ru = {x['id']: x for x in json.loads(ru_path.read_text(encoding='utf-8'))}

    # тексты эффектов: docs/reference-data/consumables.json (name_ru → effect_ru)
    effects = {}
    ref = repo / 'docs' / 'reference-data' / 'consumables.json'
    if ref.exists():
        for x in json.loads(ref.read_text(encoding='utf-8')):
            if x.get('name_ru') and x.get('effect_ru'):
                effects[_norm(x['name_ru'])] = x['effect_ru']

    items = []
    for x in en:
        r = ru.get(x['id'], {})
        name = r.get('name') or x['id']
        effect = effects.get(_norm(name), '')
        hp = x.get('hpHealed')
        hp_src = 'data' if hp is not None else ''
        if hp is None and effect:
            m = re.search(r'\+(\d+)\s*ОЗ', effect)   # «+2 ОЗ» в тексте эффекта
            if m:
                hp, hp_src = int(m.group(1)), 'effect'
        items.append({
            'id': x['id'],
            'name': name,
            'alias': _slug(name),
            'weight': x.get('weight'),
            'cost': x.get('cost'),
            'rarity': x.get('rarity'),
            'hp': hp,
            'hp_source': hp_src,
            'irradiated': bool(x.get('irradiated')),
            'alcohol': bool(x.get('isAlcohol')),
            'effect': effects.get(_norm(name), ''),
            'effect_key': x.get('effectKey') or '',
            'positive_label': r.get('positiveEffectLabel') or '',
            'negative_label': r.get('negativeEffectLabel') or '',
            'image': '',
            'descr': '',
        })
    DATA.write_text(json.dumps({'schema': 'f2d20.drinks/v1',
                                'source': 'companion: consumables/drinks.json, '
                                          'i18n/ru-RU, docs/reference-data/consumables.json',
                                'items': items},
                               ensure_ascii=False, indent=1), encoding='utf-8')
    no_effect = [i['name'] for i in items if not i['effect']]
    print('данные: %d позиций → %s' % (len(items), DATA.relative_to(ROOT)))
    if no_effect:
        print('  без текста эффекта: %s' % ', '.join(no_effect))
    return items


def load():
    if not DATA.exists():
        sys.exit('нет %s — сначала: python3 tools/build_drinks.py --refresh' % DATA)
    return json.loads(DATA.read_text(encoding='utf-8'))['items']


# ------------------------------------------------------------------ превью ---
# Bootstrap в превью нужен только для обвязки: сетка статьи (.row/.col-lg-*)
# описана в assets/catalog.css. Поэтому ссылка на bootstrap — если файл есть,
# иначе страница всё равно читается (после пересоздания песочницы out/ пустой).
BOOTSTRAP = ROOT / 'out' / 'vendor' / 'bootstrap.min.css'

HEAD = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s — превью</title>
%(bootstrap)s<link rel="stylesheet" href="../../assets/catalog.css">
<link rel="stylesheet" href="../../assets/custom.css">
<style>body{background:#f7f3ec;padding:18px 0;font-family:system-ui,sans-serif;margin:0}
.pv-bar{margin:0 auto 14px;max-width:1140px;padding:0 15px}
.pv-bar a{color:#8a3b12}</style>
</head><body>
<div class="pv-bar"><a href="../preview-drinks.html">← все напитки</a></div>
%(body)s
</body></html>
"""


def write_views(items, pages):
    VIEW.mkdir(parents=True, exist_ok=True)
    for item, frag in zip(items, pages):
        body = frag
        (VIEW / (item['alias'] + '.html')).write_text(
            HEAD % {'title': item['name'], 'body': body,
                    'bootstrap': ('<link rel="stylesheet" href="../vendor/bootstrap.min.css">\n'
                                  if BOOTSTRAP.exists() else '')}, encoding='utf-8')

    lis = ''.join(
        '<li><a href="drinks-view/%s.html" target="pv">%s</a>'
        '<span class="pv-meta">%s ОЗ · %s кр. · ред. %s</span></li>'
        % (i['alias'], i['name'].replace('<', '&lt;'),
           '—' if i.get('hp') is None else i.get('hp'),
           '—' if i.get('cost') is None else i.get('cost'),
           '—' if i.get('rarity') is None else i.get('rarity'))
        for i in items)
    PREVIEW.write_text("""<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Напитки — превью раздела</title>
%(bootstrap)s<style>
body{margin:0;font:14px/1.45 system-ui,sans-serif;background:#1b1b1b;color:#eee}
.wrap{display:flex;height:100vh}
nav{width:290px;flex:0 0 290px;overflow:auto;background:#242424;padding:14px}
nav h1{font-size:15px;margin:0 0 4px}
nav p{margin:0 0 10px;color:#9a9a9a;font-size:12px}
nav ul{list-style:none;margin:0;padding:0}
nav li{padding:6px 8px;border-radius:6px}
nav li:hover{background:#333}
nav a{color:#f0c46a;text-decoration:none}
.pv-meta{display:block;color:#8d8d8d;font-size:11px}
.pv-links a{color:#7fb3d5}
iframe{flex:1;border:0;background:#f7f3ec}
</style></head><body><div class="wrap">
<nav><h1>Напитки · %(n)d</h1>
<p>Превью вёрстки 7+4. Фрагменты статей — <code>out/drinks/</code>.</p>
<p class="pv-links"><a href="/previews">другие превью</a> · <a href="/out/token-studio.html" target="_top">студия токенов</a></p>
<ul>%(lis)s</ul></nav>
<iframe name="pv" src="drinks-view/%(first)s.html"></iframe>
</div></body></html>
""" % ({'bootstrap': ('<link rel="stylesheet" href="vendor/bootstrap.min.css">'
                            if BOOTSTRAP.exists() else ''),
        'n': len(items), 'lis': lis, 'first': items[0]['alias'] if items else ''}),
        encoding='utf-8')


# ---------------------------------------------------------------------- main ---
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--refresh', action='store_true')
    ap.add_argument('--out', action='store_true')
    ap.add_argument('--push', action='store_true')
    ap.add_argument('--publish', action='store_true')
    ap.add_argument('--only', nargs='*')
    ap.add_argument('--upload-images', metavar='DIR',
                    help='папка с файлами <alias>.png|jpg|webp — залить в /images/drinks '
                         'и прописать в данных (нужен JOOMLA_TOKEN)')
    args = ap.parse_args()

    items = refresh() if args.refresh else load()

    if args.upload_images:
        if not TOKEN:
            sys.exit('для --upload-images нужен JOOMLA_TOKEN')
        from make_pages.joomla_api import JoomlaAPI
        api = JoomlaAPI(SITE, TOKEN)
        api.ensure_dir(IMG_BASE)
        want = {i['alias']: i for i in items}
        sent = 0
        for f in sorted(Path(args.upload_images).iterdir()):
            if f.suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp', '.gif'):
                continue
            it = want.get(f.stem)
            if not it:
                print('  нет такого напитка: %s' % f.name)
                continue
            name = f.stem + ('.jpg' if f.suffix.lower() == '.jpeg' else f.suffix.lower())
            data = f.read_bytes()
            try:
                action = 'exists' if api.file_exists(IMG_BASE + '/' + name) else \
                    api.upload_file(IMG_BASE, name, data)
            except Exception as e:                                # noqa: BLE001
                print('  ! %s: %s' % (f.name, e))
                continue
            it['image'] = name
            sent += 1
            print('  %-8s %s' % (action, name))
        if sent:
            raw = json.loads(DATA.read_text(encoding='utf-8'))
            raw['items'] = items
            DATA.write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding='utf-8')
            print('картинок прописано: %d (пересборка страниц ниже)' % sent)
    if args.only:
        items = [i for i in items if i['alias'] in set(args.only)]

    pages, no_img, no_effect = [], [], []
    for it in items:
        img = it.get('image') or ''
        src = (IMG_BASE + '/' + img) if img else None
        if not img:
            no_img.append(it['name'])
        if not (it.get('effect') or it.get('positive_label')):
            no_effect.append(it['name'])
        pages.append(build_page(it, img_src=src, descr=it.get('descr') or None))

    if args.out or not args.push:
        OUT.mkdir(parents=True, exist_ok=True)
        for it, frag in zip(items, pages):
            (OUT / (it['alias'] + '.html')).write_text(frag, encoding='utf-8')
        write_views(items, pages)
        print('собрано: %d фрагментов → %s' % (len(pages), OUT.relative_to(ROOT)))
        print('превью: %s' % PREVIEW.relative_to(ROOT))
        if no_img:
            print('  без картинки (место зарезервировано): %d' % len(no_img))
        if no_effect:
            print('  без текста эффекта: %s' % ', '.join(no_effect))

    if not args.push:
        return
    if not TOKEN:
        sys.exit('нужен JOOMLA_TOKEN (или константа TOKEN в файле)')

    from make_pages.joomla_api import JoomlaAPI
    api = JoomlaAPI(SITE, TOKEN)
    cat_id, action = api.ensure_category(CAT_TITLE, CAT_ALIAS, CAT_PARENT,
                                        published=1 if args.publish else 0)
    print('категория «%s» (%s): id %d, %s' % (CAT_TITLE, CAT_ALIAS, cat_id, action))
    state = 1 if args.publish else 0
    ok, fail = 0, []
    for it, frag in zip(items, pages):
        try:
            what, art_id = api.upsert_article(it['name'], it['alias'], frag, cat_id, state=state)
            ok += 1
            print('  %-8s %-26s id %s' % (what, it['name'], art_id))
        except Exception as e:                                   # noqa: BLE001
            fail.append((it['alias'], str(e)[:160]))
    print('выложено: %d | ошибок: %d | state=%d' % (ok, len(fail), state))
    for f in fail[:10]:
        print('  !', f)


if __name__ == '__main__':
    main()
