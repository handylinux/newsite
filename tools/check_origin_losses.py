#!/usr/bin/env python3
"""
check_origin_losses.py — сторож «ничего не потеряли при переносе».

Две проверки по каждой собранной статье происхождения:
  1) НАЗВАНИЯ ЧЕРТ: у плашки черт в out/origins/<alias>.html должен быть
     заголовок с названием («Черта: Цепь, которая связывает»), а не голое
     «ЧЕРТА» / «ЧЕРТЫ …».
  2) ПОТЕРЯННЫЙ ТЕКСТ: предложения старой статьи (миграционный дамп
     oldsite/articles.json) ищутся среди предложений новой — если похожесть
     ниже порога, фрагмент считается потерянным.

Запуск: python3 tools/check_origin_losses.py [-v]
"""
import difflib
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OLD = Path('/home/user/migration/restore/oldsite/articles.json')
OUT = ROOT / 'out' / 'origins'

OLD_IDS = {'bos': 2, 'dikar': None, 'nkr': None, 'minitmen': 126, 'atom': None}
ALIASES = {'bos': 'posvyashchjonnyj-v-bratstvo-stali', 'dikar': 'dikar',
           'nkr': 'zhitel-nkr', 'minitmen': 'minitmen', 'atom': 'ditya-atoma'}
RATIO = 0.70


def plain(s):
    s = re.sub(r'<br\s*/?>|</p>|</li>|</h\d>', ' ', s)
    s = re.sub(r'<[^>]+>', '', s)
    s = html.unescape(s).replace('\xa0', ' ')
    return re.sub(r'\s+', ' ', s).strip()


def norm(s):
    return re.sub(r'[^а-яa-z0-9]+', ' ', s.replace('ё', 'е').lower()).strip()


def sentences(txt):
    return [p.strip() for p in re.split(r'(?<=[.!?])\s+', txt) if len(p.strip()) >= 40]


def trait_titles(frag_html):
    return [re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', t))).strip()
            for t in re.findall(r'<h3 class="note-title">(.*?)</h3>', frag_html, re.S)]


def main():
    verbose = '-v' in sys.argv
    old = {int(a['id']): a for a in json.load(OLD.open(encoding='utf-8'))}
    problems = 0

    for key, oid in OLD_IDS.items():
        frag_path = OUT / (ALIASES[key] + '.html')
        frag = frag_path.read_text(encoding='utf-8')
        print('== %s' % ALIASES[key])

        # 1) названия черт: голое «ЧЕРТА» допустимо только как заголовок ГРУППЫ,
        #    внутри которой идут именованные спойлеры; одиночная черта обязана иметь название
        for blk in re.findall(r'<div class="note-block">(.*?)(?=<div class="sec-block"|<div class="row |\Z)',
                              frag, re.S):
            t = re.search(r'note-title">(.*?)</h3>', blk, re.S)
            title = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', t.group(1)))).strip() if t else '—'
            named = re.findall(r'asp-h" type="button">(.*?)<span', blk, re.S)
            bare = bool(re.fullmatch(r'(?i)черт[аы]?[:\s]*', title))
            if bare and not named:
                print('   ❌ одиночная черта без названия: «%s»' % title)
                problems += 1
            elif bare:
                print('   ✅ группа «%s» — черты внутри: %s' % (title, ', '.join(n.strip() for n in named)))
            else:
                print('   ✅ черта: %s' % title)

        # 2) потерянный текст
        if oid is None or oid not in old:
            print('   · сверять текст не с чем: старой статьи в дампе нет')
            continue
        a = old[oid]
        new_txt = nl = norm(plain(frag))
        new_sent = [norm(s) for s in sentences(plain(frag))]
        lost = []
        for s in sentences(plain((a.get('introtext') or '') + ' ' + (a.get('fulltext') or ''))):
            ns = norm(s)
            best = max((difflib.SequenceMatcher(None, ns, t).ratio() for t in new_sent), default=0)
            if best < RATIO:
                lost.append((round(best, 2), s))
        if lost:
            print('   ⚠️  фрагментов старого текста нет в новом: %d' % len(lost))
            for r, s in lost:
                print('      %.2f · %s' % (r, s[:200]))
            problems += len(lost)
        else:
            print('   ✅ потерянного текста не найдено')
    print('\nпроблем: %d' % problems)


if __name__ == '__main__':
    main()
