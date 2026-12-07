# -*- coding: utf-8 -*-
"""
upload_images.py — перенос картинок на сайт через media-API.

Оружие: карта out/weapons/weapons-images.json (старый путь -> новый
images/weapons/<alias>.<ext>); старый файл качается с живого сайта и
заливается под новым именем.

Броня: старых путей в overrides нет — hero-картинка вынимается из HTML
старой статьи (по alias, самая старая копия), качается и заливается как
images/armor/<alias>.<ext>.

Идемпотентно: уже залитые (state-файл или file_exists) пропускаются.
Запуск:  JOOMLA_SITE=... JOOMLA_TOKEN=... python3 tools/upload_images.py [weapons|armor|all]
"""
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from make_pages.joomla_api import JoomlaAPI, JoomlaAPIError  # noqa: E402

SITE = os.environ['JOOMLA_SITE']
api = JoomlaAPI(SITE, os.environ['JOOMLA_TOKEN'])
STATE = os.path.join(ROOT, 'out', 'images-upload-state.json')


def fetch_url(url):
    return urllib.request.urlopen(
        urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}),
        timeout=60).read()


def load_state():
    return json.load(open(STATE, encoding='utf-8')) if os.path.exists(STATE) else {}


def save_state(st):
    json.dump(st, open(STATE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def upload_one(dest_full, url):
    """dest_full вида /images/weapons/x.png; пропускает уже существующие."""
    if api.file_exists(dest_full):
        return 'exists'
    data = fetch_url(url)
    d, _, name = dest_full.rpartition('/')
    api.ensure_dir(d)
    return api.upload_file(d, name, data)


def do_weapons(st):
    mf = json.load(open(os.path.join(ROOT, 'out', 'weapons', 'weapons-push.json'),
                        encoding='utf-8'))
    fails, ok = [], 0
    for i, x in enumerate(mf):
        dest = '/' + x['image_new'].lstrip('/')
        key = 'w:' + x['alias']
        if st.get(key):
            ok += 1
            continue
        try:
            r = upload_one(dest, SITE + '/' + x['image_old'].lstrip('/'))
            st[key] = r
            ok += 1
        except (JoomlaAPIError, Exception) as e:  # noqa: B902
            fails.append({'alias': x['alias'], 'error': str(e)[:160]})
            print('  ! %s: %s' % (x['alias'], str(e)[:100]))
        if (i + 1) % 20 == 0:
            print('  оружия: %d/%d (ошибок %d)' % (i + 1, len(mf), len(fails)))
            save_state(st)
    save_state(st)
    print('оружия: залито %d из %d, ошибок %d' % (ok, len(mf), len(fails)))
    return fails


def do_armor(st):
    """hero-картинка старой статьи (по alias, самая старая копия)."""
    sys.path.insert(0, ROOT)
    from make_pages.weapons import _norm  # noqa: F401  (не нужен, оставлен для ясности)
    aliases = [f[:-5] for f in sorted(os.listdir(os.path.join(ROOT, 'out')))
               if f.endswith('.html')]
    fails, ok = [], 0
    for alias in aliases:
        key = 'a:' + alias
        if st.get(key):
            ok += 1
            continue
        dest = '/images/armor/%s.png' % alias
        try:
            if api.file_exists(dest):
                st[key] = 'exists'
                ok += 1
                continue
            # старая статья: ищем по alias, берём самую старую (до реставрации)
            cand = sorted([(int(a['id']), a['attributes'].get('created') or '')
                           for a in api.iter_articles()
                           if a['attributes'].get('alias') == alias],
                          key=lambda x: x[1])
            if not cand:
                fails.append({'alias': alias, 'error': 'старая статья не найдена'})
                continue
            aid = cand[0][0]
            html = fetch_url('%s/index.php?option=com_content&view=article&id=%d'
                             % (SITE, aid)).decode('utf-8', 'replace')
            # первая контентная картинка (после начала тела статьи)
            body = html[html.find('articleBody'):] if 'articleBody' in html else html
            m = re.search(r'src="([^"]+images/[^"]+\.(?:png|jpe?g|webp|gif))"', body)
            if not m:
                fails.append({'alias': alias, 'error': 'картинка в старой статье не найдена'})
                print('  ! %s: нет картинки' % alias)
                continue
            src = m.group(1)
            if src.startswith('//'):
                src = 'https:' + src
            elif src.startswith('/'):
                src = SITE + src
            r = upload_one(dest, src)
            st[key] = r + ' (из id=%d)' % aid
            ok += 1
            print('  %s <- %s [%s]' % (dest, src.rsplit('/', 1)[-1], r))
        except (JoomlaAPIError, Exception) as e:  # noqa: B902
            fails.append({'alias': alias, 'error': str(e)[:160]})
            print('  ! %s: %s' % (alias, str(e)[:100]))
    save_state(st)
    print('броня: залито %d из %d, ошибок %d' % (ok, len(aliases), len(fails)))
    return fails


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else 'all'
    st = load_state()
    if what in ('weapons', 'all'):
        do_weapons(st)
    if what in ('armor', 'all'):
        do_armor(st)


if __name__ == '__main__':
    main()
