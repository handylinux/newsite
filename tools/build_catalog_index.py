#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_catalog_index.py — индекс каталога: «{Токен}» → ссылка на страницу.

Задача
------
Автор пишет в статье `{Боевой нож}` или `{10-мм пистолета}` и не думает ни о
ссылке, ни о категории, ни о падеже. Скрипт один раз собирает базу предметов
(каноничное имя, адрес страницы, синонимы, все словоформы) и отдаёт её плагину
`plg_content_f2d20`, который на выводе меняет токен на ссылку. Правится база —
меняются ссылки во всех статьях сразу.

Морфологии на сервере нет: все словоформы считаются здесь (pymorphy3, если
установлен) и попадают в плоский словарь `plugins-src/f2d20/catalog-keys.json`.

Источники
---------
  companion-репозиторий  имена RU: оружие, броня, силовая броня, одежда,
                         еда/напитки/препараты/журналы, товар, диковинки, хлам
  overrides/weapons-dump.json   заголовки и алиасы 140 страниц оружия
  c54016_fallout_2d20_ru.sql.gz  статьи старого сайта: еда, бестиарий,
                         происхождения + корпус текстов для проверки токенов
  overrides/catalog-index.json  РУЧНОЕ: разделы (префиксы URL), алиасы,
                         исключения, предметы вне companion, игнор-токены
  datacache/site-catalog.json   выгрузка базы сайта (--from-site): реальные
                         адреса и опубликованные страницы — главный источник
                         правды после публикации

Что получается
--------------
  datacache/catalog-index.json          полный индекс (в git не входит)
  plugins-src/f2d20/catalog-keys.json   словарь для плагина (в git входит)
  docs/catalog-index.md                 отчёт: что связано, что ждёт страницы,
                                        какие токены не распознаны
  out/catalog-index-report.json         то же машинно (для студии и проверок)

Команды
-------
  python3 tools/build_catalog_index.py                    # собрать всё
  python3 tools/build_catalog_index.py --search "трость"  # семантический поиск
  python3 tools/build_catalog_index.py --check            # токены в статьях
  python3 tools/build_catalog_index.py --render file.html # как это выведет плагин
  python3 tools/build_catalog_index.py --from-site        # адреса из базы сайта
  python3 tools/build_catalog_index.py --verify           # HTTP-проверка ссылок
  python3 tools/build_catalog_index.py --stats

Ничего не публикует и не правит статьи: только файлы индекса и отчёты.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import unicodedata
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, 'tools')
sys.path.insert(0, TOOLS)
sys.path.insert(0, ROOT)

from joomla_dump import Dump, find_tokens, plain_text  # noqa: E402

OVERRIDES = os.path.join(ROOT, 'overrides', 'catalog-index.json')
WEAPONS_DUMP = os.path.join(ROOT, 'overrides', 'weapons-dump.json')
TERMS = os.path.join(ROOT, 'plugins-src', 'f2d20', 'terms.json')
INDEX_JSON = os.path.join(ROOT, 'datacache', 'catalog-index.json')
PLUGIN_KEYS = os.path.join(ROOT, 'plugins-src', 'f2d20', 'catalog-keys.json')
SITE_JSON = os.path.join(ROOT, 'datacache', 'site-catalog.json')
REPORT_MD = os.path.join(ROOT, 'docs', 'catalog-index.md')
REPORT_JSON = os.path.join(ROOT, 'out', 'catalog-index-report.json')

# типы, которые не оборачиваются токеном-ссылкой по своей природе
NON_COUNTABLE = {'armor', 'power_armor', 'table', 'currency', 'bestiary', 'origin'}
TYPE_TITLES = {
    'weapon': 'Оружие', 'armor': 'Броня', 'power_armor': 'Силовая броня',
    'food': 'Еда', 'drink': 'Напитки', 'chem': 'Препараты',
    'magazine': 'Журналы', 'clothes': 'Одежда', 'goods': 'Общий товар',
    'oddity': 'Диковинки', 'junk': 'Хлам', 'bestiary': 'Бестиарий',
    'origin': 'Происхождения', 'table': 'Таблицы', 'currency': 'Валюта',
    'item': 'Предметы',
}

# --------------------------------------------------------------- нормализация ---
_QUOTES = '«»„“”"\'`'
_DASHES = {'\u2013': '-', '\u2014': '-', '\u2212': '-', '\u2011': '-'}


def norm(text):
    """Ключ поиска. ОДНА И ТА ЖЕ логика в трёх местах:

    tools/build_catalog_index.py (здесь), plugins-src/f2d20/f2d20.php и
    assets/token-studio.js. Меняешь — меняй везде (тест:
    python3 tools/test_catalog_index.py + node tools/test_token_studio.js).

    1. нижний регистр, ё → е;
    2. кавычки убираются, тире схлопываются в дефис;
    3. неразрывные пробелы → обычные, пробелы схлопываются;
    4. висячие точки/запятые/двоеточия срезаются.
    """
    s = unicodedata.normalize('NFC', text or '')
    s = s.replace('ё', 'е').replace('Ё', 'е')
    s = s.lower()
    for a, b in _DASHES.items():
        s = s.replace(a, b)
    s = ''.join(ch for ch in s if ch not in _QUOTES and ch not in '{}')
    s = s.replace('\u00a0', ' ')
    s = re.sub(r'\s+', ' ', s)
    return s.strip(' .,;:!?—–-')


def norm_loose(text):
    """Мягче, чем norm(): для сопоставления имён с заголовками статей.

    Убирает содержимое скобок, дефисы, лишние пробелы и слова-бренды вида
    «БламКо»/«Ням-ням» — только для ПРОВЕРКИ совпадения, в ключи не идёт.
    """
    s = norm(text)
    s = re.sub(r'\([^)]*\)', ' ', s)
    s = s.replace('-', ' ')
    s = re.sub(r'\s+', ' ', s).strip()
    return s


def slugify(title):
    """Транслит как в make_pages.data.slugify (адреса страниц строятся им)."""
    try:
        from make_pages.data import slugify as _slug
        return _slug(title)
    except Exception:
        tr = {'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e',
              'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'j', 'к': 'k', 'л': 'l', 'м': 'm',
              'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
              'ф': 'f', 'х': 'kh', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'shch',
              'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya'}
        s = ''.join(tr.get(c, c) for c in (title or '').lower())
        s = re.sub(r'[^a-z0-9-]', '', s)
        return re.sub(r'-{2,}', '-', s).strip('-')


# ------------------------------------------------------------------ морфология ---
CASES = ('nomn', 'gent', 'datv', 'accs', 'ablt', 'loct')
NUMBERS = ('sing', 'plur')


def _cap_like(src, out):
    """Регистр как в исходном слове: «Нюка-Кола» → «Нюка-Колы», «Т-51» → «Т-51»."""
    if src[:1].isupper():
        out = out[:1].upper() + out[1:]
    if '-' in src and '-' in out:
        head, _, tail = out.rpartition('-')
        if src.rpartition('-')[2][:1].isupper():
            tail = tail[:1].upper() + tail[1:]
        out = head + '-' + tail
    return out


class Morph(object):
    """Словоформы русских названий. pymorphy3 — по возможности.

    Без pymorphy3 индекс всё равно собирается: формы = каноничное имя +
    алиасы. Тогда в отчёте предупреждение, а токены в падежах не находятся.
    """

    def __init__(self):
        self.ok = False
        self.morph = None
        try:
            import pymorphy3
            self.morph = pymorphy3.MorphAnalyzer()
            self.ok = True
        except Exception:
            self.morph = None

    def _parses(self, word):
        return self.morph.parse(word)

    SKIP_POS = ('PREP', 'CONJ', 'PRCL', 'INTJ', 'NPRO')
    PROPER = {'Name', 'Surn', 'Patr', 'Geox', 'Orgn', 'Trad'}

    def _fixed_modifier(self, word):
        """Слово НЕ склоняем: «Костюм бродяги», «Броня охранника Волт-Тек».

        Постпозитивное несогласованное определение стоит в родительном падеже
        и не меняется («нет Костюма бродяги»). Имена собственные (Томпсон,
        Волт-Тек) — наоборот, склоняются; но «Волт-Тек» pymorphy принимает за
        глагол, такие слова оставляем как есть.
        """
        ps = self._parses(word)
        if not ps:
            return True
        tag = ps[0].tag
        if tag.POS in ('VERB', 'INFN', 'GRND'):
            return True
        if tag.POS == 'NOUN' and not (self.PROPER & set(tag.grammemes)):
            return True
        return False

    ADJ_END = (('ый', 'masc'), ('ий', 'masc'), ('ой', 'masc'),
               ('ая', 'femn'), ('яя', 'femn'),
               ('ое', 'neut'), ('ее', 'neut'))

    SOFT_END = {'gent': 'я', 'datv': 'ю', 'ablt': 'ем', 'loct': 'е'}

    def _soft_forms(self, word):
        """Мужской -ь без словарного разбора: дутень → дутеня, дутеню, дутеней."""
        low = word.lower()
        if not low.endswith('ь') or len(low) < 3:
            return []
        stem = low[:-1]
        out = []
        for tail in ('я', 'ю', 'ем', 'е', 'и', 'ей'):
            form = _cap_like(word, stem + tail)
            if form not in out:
                out.append(form)
        return out

    def _gender(self, words, head, parses):
        """Род названия: по прилагательному перед головным словом, иначе по нему.

        Окончание надёжнее разбора: «Боевой» pymorphy разбирает и как женский
        («боевой» ← «боевая»), из-за чего выходило «Боевая нож». «Печёный
        дутень» — наоборот: существительное разобрано как женское, а
        прилагательное выдаёт мужской род.
        """
        for i in range(head):
            ps = parses[i]
            if not ps or ps[0].tag.POS not in ('ADJF', 'PRTF'):
                continue
            low = words[i].lower()
            for end, g in self.ADJ_END:
                if low.endswith(end):
                    return g
            if ps[0].tag.gender:
                return ps[0].tag.gender
        return parses[head][0].tag.gender if parses[head] else None

    def _agree(self, word, case, number, gender, anim=None):
        """Одна словоформа слова в падеже/числе (согласование по роду).

        pymorphy даёт несколько разборов; выбираем тот, что стоит в словарной
        форме (normal_form == само слово) — иначе «Нюка-Кола» склоняется как
        «нюк-кол» («Нюка-Кола» → «Нюков-Колов»). Если такого нет — берём самый
        вероятный разбор, у которого результат совпал по тегу (падеж+число).
        """
        parses = self._parses(word)
        if not parses:
            return word
        low = word.lower()
        lemmas = [p for p in parses if p.normal_form == low]
        pool = (lemmas or parses)[:5]
        if gender:
            # род берём от прилагательного («Печёный дутень», а не «Печёная»):
            # среди разборов существительного ищем тот же род
            same = [p for p in pool if p.tag.POS == 'NOUN' and p.tag.gender == gender]
            if same:
                pool = same
        grams = {case, number}
        scored = []
        for p in pool:
            pos = p.tag.POS
            if pos in self.SKIP_POS:
                continue
            want = set(grams)
            if number == 'sing' and pos in ('ADJF', 'ADJS', 'PRTF', 'PRTS') and gender:
                want.add(gender)
            if case == 'accs' and pos in ('ADJF', 'ADJS', 'PRTF', 'PRTS'):
                # без одушевлённости pymorphy даёт «Боевого нож»
                want.add(anim or 'inan')
            try:
                inf = p.inflect(want)
            except Exception:
                inf = None
            if not inf or inf.tag.case != case or inf.tag.number != number:
                continue
            scored.append((p.score, inf.word))
        if not scored:
            return word
        out = max(scored, key=lambda x: x[0])[1]
        return _cap_like(word, out)

    def _soft_form(self, word, case, number):
        """Мужской -ь без словарного разбора: дутень → дутеня/дутеню/дутенем.

        Возвращает None, если слово не подходит (не на -ь).
        """
        low = word.lower()
        if not low.endswith('ь') or len(low) < 3:
            return None
        stem = low[:-1]
        table = {
            ('nomn', 'sing'): 'ь', ('gent', 'sing'): 'я', ('datv', 'sing'): 'ю',
            ('accs', 'sing'): 'я', ('ablt', 'sing'): 'ем', ('loct', 'sing'): 'е',
            ('nomn', 'plur'): 'и', ('gent', 'plur'): 'ей', ('datv', 'plur'): 'ям',
            ('accs', 'plur'): 'и', ('ablt', 'plur'): 'ями', ('loct', 'plur'): 'ях',
        }
        if (case, number) not in table:
            return None
        return _cap_like(word, stem + table[(case, number)])

    def forms(self, name):
        """Все падежные формы названия (включая исходную)."""
        name = (name or '').strip()
        if not name:
            return []
        if not self.ok:
            return [name]
        words = name.split(' ')
        parses = [self._parses(w) for w in words]
        head = None
        for i, ps in enumerate(parses):
            if ps and ps[0].tag.POS == 'NOUN':
                head = i
                break
        if head is None:
            head = 0
        if ':' in name:
            # «Лесной житель: Домашняя стряпня» — подзаголовок после двоеточия
            # не склоняем, а первую часть склоняем как обычное название
            head_part, sep, tail = name.partition(':')
            if not head_part.strip():
                return [name]
            out = []
            for hf in self.forms(head_part.strip()):
                phrase = hf + sep + tail
                if phrase not in out:
                    out.append(phrase)
            return out or [name]
        gender = self._gender(words, head, parses)
        hp = parses[head][0] if parses[head] else None
        anim = 'anim' if (hp is not None and 'anim' in hp.tag.grammemes) else 'inan'
        soft = bool(gender == 'masc' and hp is not None and hp.tag.POS == 'NOUN'
                    and hp.tag.gender not in (None, 'masc')
                    and words[head].lower().endswith('ь'))

        out = []
        for case in CASES:
            for number in NUMBERS:
                parts = []
                broken = False
                frozen = False
                for i, w in enumerate(words):
                    ps = parses[i]
                    if ps and ps[0].tag.POS == 'PREP':
                        frozen = True          # «с мягким панцирем» — не трогаем
                    if w.endswith(':'):
                        frozen = True          # «Лесной житель: Домашняя стряпня»
                    if frozen:
                        parts.append(w)        # подзаголовок и хвост неизменны
                        continue
                    if i == head:
                        parts.append(self._agree(w, case, number, None, anim))
                        continue
                    nxt = words[i + 1] if i + 1 < len(words) else ''
                    if self._fixed_modifier(w) or (i > head and nxt and self._fixed_modifier(nxt)):
                        # «ближнего боя»: прилагательное внутри неизменяемого оборота
                        parts.append(w)
                        continue
                    form = self._agree(w, case, number, gender, anim)
                    pos0 = parses[i][0].tag.POS if parses[i] else ''
                    if (form == w and case != 'nomn' and pos0 in ('ADJF', 'ADJS', 'PRTF', 'PRTS')
                            and w != self._base_form(w)):
                        # прилагательное не согласовалось («Боевого нож») — форма негодная
                        broken = True
                        break
                    parts.append(form)
                if broken:
                    continue
                phrase = ' '.join(p for p in parts if p)
                if phrase and phrase not in out:
                    out.append(phrase)
                if soft:
                    alt = self._soft_form(words[head], case, number)
                    if alt and alt != parts[head]:
                        dup = list(parts)
                        dup[head] = alt
                        alt_phrase = ' '.join(p for p in dup if p)
                        if alt_phrase and alt_phrase not in out:
                            out.append(alt_phrase)
        return out

    def _base_form(self, word):
        ps = self._parses(word)
        return ps[0].normal_form if ps else word.lower()

    def count_forms(self, name):
        """1 / 2–4 / 5+ для исчисляемых: стимпак / стимпака / стимпаков."""
        if not self.ok:
            return {'one': name, 'few': name, 'many': name}
        return {'one': self._phrase(name, 'nomn', 'sing') or name,
                'few': self._phrase(name, 'gent', 'sing') or name,
                'many': self._phrase(name, 'gent', 'plur') or name}

    def _phrase(self, name, case, number):
        words = name.split(' ')
        parses = [self._parses(w) for w in words]
        head = 0
        for i, ps in enumerate(parses):
            if ps and ps[0].tag.POS == 'NOUN':
                head = i
                break
        gender = self._gender(words, head, parses)
        parts = []
        frozen = False
        for i, w in enumerate(words):
            ps = parses[i]
            if ps and ps[0].tag.POS == 'PREP':
                frozen = True
            if i != head and (frozen or self._fixed_modifier(w)):
                parts.append(w)
            else:
                parts.append(self._agree(w, case, number, None if i == head else gender))
        return ' '.join(p for p in parts if p)


# -------------------------------------------------------------------- источники ---
def read_json(path, default=None):
    try:
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)
    except (IOError, ValueError):
        return default


def load_overrides():
    data = read_json(OVERRIDES, {})
    if not data:
        sys.exit('нет %s — без ручных правил индекс не собрать' % OVERRIDES)
    return data


def config():
    return read_json(os.path.join(ROOT, 'config.json'), {}) or {}


def companion_names(cfg):
    """Имена из companion-репозитория по разделам (или {} если клона нет)."""
    repo = cfg.get('repo_dir') or os.environ.get('F2D20_REPO')
    cands = [repo, os.environ.get('F2D20_REPO'), '/tmp/f2companion',
             os.path.join(ROOT, '..', 'Fallout-2d20-companion'),
             os.path.join(ROOT, 'Fallout-2d20-companion')]
    base = None
    for c in cands:
        if c and os.path.isdir(c):
            base = c
            break
    out = {'repo': base, 'weapon': [], 'armor': [], 'power_armor': [], 'clothes': [],
           'food': [], 'drink': [], 'chem': [], 'magazine': [], 'goods': [],
           'oddity': [], 'junk': [], 'item': []}
    if not base:
        return out
    ru = os.path.join(base, 'modules', 'fallout', 'i18n', 'ru-RU', 'data')
    if not os.path.isdir(ru):                     # старый расклад репозитория
        ru = os.path.join(base, 'data', 'companion', 'i18n', 'ru-RU')
    if not os.path.isdir(ru):
        return out

    def names_list(rel):
        d = read_json(os.path.join(ru, rel), [])
        return [x.get('name') for x in d if isinstance(x, dict) and x.get('name')]

    def names_groups(rel, key, skip=()):
        """Названия ГРУПП (броня: страница = набор, а не деталь)."""
        d = read_json(os.path.join(ru, rel), {})
        out = []
        for group in (d or {}).get(key) or []:
            t = group.get('type')
            if t and group.get('categoryKey') not in skip:
                out.append(t)
        return out

    def names_group_items(rel, key):
        """Названия ПРЕДМЕТОВ внутри групп (одежда: страница = предмет)."""
        d = read_json(os.path.join(ru, rel), {})
        out = []
        for group in (d or {}).get(key) or []:
            for it in group.get('items') or []:
                if it.get('name'):
                    out.append(it['name'])
        return out

    out['weapon'] = names_list('equipment/weapons/weapons.json') or \
        names_list('equipment/weapons.json')
    out['armor'] = names_groups('equipment/armor/armor.json', 'armor')
    out['power_armor'] = names_groups('equipment/armor/powerArmor.json', 'powerArmor')
    out['clothes'] = names_group_items('equipment/armor/clothes.json', 'clothes')
    out['food'] = names_list('consumables/food.json')
    out['drink'] = names_list('consumables/drinks.json')
    out['chem'] = names_list('consumables/chems.json')
    out['magazine'] = names_list('consumables/magazines.json')
    out['goods'] = names_list('equipment/general_goods.json')
    out['oddity'] = names_list('equipment/oddities.json')
    out['junk'] = names_list('junk/junk.json')
    out['item'] = names_list('equipment/items.json')
    # оружие: у «Кулаков» страницы нет
    out['weapon'] = [n for n in out['weapon'] if norm(n) != 'кулаки']
    return out


# ----------------------------------------------------------------------- предмет ---
class Item(object):
    def __init__(self, name, type_, url=None, aliases=None, note='', source='',
                 countable=None, forms_extra=None, id_=None):
        self.name = (name or '').strip()
        self.type = type_
        self.url = url
        self.aliases = list(aliases or [])
        self.note = note
        self.source = source
        self.countable = (type_ not in NON_COUNTABLE) if countable is None else bool(countable)
        self.forms_extra = list(forms_extra or [])
        self.id = id_ or '%s:%s' % (type_, slugify(self.name) or 'item')
        self.forms = []
        self.count_forms = None
        self.url_source = 'composed' if url else 'none'

    def as_dict(self):
        return {'id': self.id, 'name': self.name, 'type': self.type,
                'url': self.url, 'url_source': self.url_source,
                'aliases': self.aliases, 'forms': self.forms,
                'count_forms': self.count_forms, 'countable': self.countable,
                'note': self.note, 'source': self.source}


# ------------------------------------------------------------------------ сборка ---
def section_url(ov, type_, *parts):
    sec = (ov.get('sections') or {}).get(type_) or {}
    if not sec.get('published') or not sec.get('prefix'):
        return None
    tail = '/'.join(p for p in parts if p)
    return sec['prefix'].rstrip('/') + ('/' + tail if tail else '')


def collect(dump, comp, ov, site=None):
    """Список Item из всех источников (без словоформ)."""
    items = []
    seen = set()

    def add(item):
        if not item.name:
            return
        key = (item.type, norm(item.name))
        if key in seen:
            return
        # ручной предмет с тем же именем заменяет пришедший из источника
        if item.source == 'overrides':
            for i, old in enumerate(items):
                if norm(old.name) == norm(item.name):
                    items[i] = item
                    seen.discard((old.type, norm(old.name)))
                    seen.add(key)
                    return
        seen.add(key)
        items.append(item)

    aliases_ov = {norm(k): v for k, v in (ov.get('aliases') or {}).items()}
    # заголовки категорий (лендинги вида «Стрелковое оружие») — не предметы
    cat_titles = {norm(c['title']) for c in dump.categories().values()}
    cat_titles |= {norm(t) for t in (ov.get('skip_titles') or [])}

    def aliases_for(name):
        return list(aliases_ov.get(norm(name), []))

    # --- оружие: канонические имена = заголовки страниц сайта (weapons-dump)
    wd = read_json(WEAPONS_DUMP, []) or []
    comp_weapons = {norm(n): n for n in comp['weapon']}
    from make_pages.weapons import CAT_ALIAS as WCAT, MANUAL_MATCH  # noqa: E402
    for rec in wd:
        title = (rec.get('title') or '').strip()
        cat_alias = WCAT.get(int(rec.get('catid') or 0))
        if not title or not cat_alias or norm(title) in cat_titles:
            continue
        if re.match(r'^категори[яи]\b', norm(title)):   # «Категории оружия» и подобные
            continue
        url = section_url(ov, 'weapon', cat_alias, rec.get('alias'))
        key = norm(title)
        target = MANUAL_MATCH.get(key, key)
        aliases = aliases_for(title)
        if target and target in comp_weapons:
            alias = comp_weapons[target]
            if norm(alias) != key:
                aliases.append(alias)
        add(Item(title, 'weapon', url, aliases, source='weapons-dump',
                 id_='weapon:%s' % (rec.get('alias') or slugify(title))))

    # --- броня / силовая броня: наборы из companion
    for type_, names in (('armor', comp['armor']), ('power_armor', comp['power_armor'])):
        for name in names:
            url = section_url(ov, type_, slugify(name))
            add(Item(name, type_, url, aliases_for(name), source='companion'))

    # --- еда: имена из companion, адреса — из статей старого сайта (алиасы совпадают)
    dump_food = {}
    dump_food_loose = {}
    for art in dump.articles(published_only=True):
        path = dump.category_path(art['catid'])
        if path[:2] == ['snaryazhenie', 'eda']:
            dump_food.setdefault(norm(art['title']), art)
            dump_food_loose.setdefault(norm_loose(art['title']), art)
    import difflib
    for name in comp['food']:
        art = dump_food.get(norm(name)) or dump_food_loose.get(norm_loose(name))
        why = 'companion+dump'
        if art is None:
            # заголовок на сайте мог отличаться словами: берём только очень
            # похожие и помечаем — такую ссылку человек должен увидеть в отчёте
            best = None
            for key, cand in dump_food_loose.items():
                r = difflib.SequenceMatcher(None, norm_loose(name), key).ratio()
                if r >= 0.86 and (best is None or r > best[0]):
                    best = (r, cand)
            if best:
                art = best[1]
                why = 'companion+dump (похожесть %.0f%%)' % (best[0] * 100)
        url = section_url(ov, 'food', art['alias']) if art else None
        add(Item(name, 'food', url, aliases_for(name),
                 source=why if art else 'companion'))

    # --- разделы без страниц (пока): имена есть, адреса нет
    for type_ in ('drink', 'chem', 'magazine', 'clothes', 'goods', 'oddity', 'junk', 'item'):
        for name in comp[type_]:
            add(Item(name, type_, section_url(ov, type_, slugify(name)),
                     aliases_for(name), source='companion'))

    # --- бестиарий: статьи старого сайта (страницы перенесены 1:1)
    for art in dump.articles(published_only=True):
        path = dump.category_path(art['catid'])
        if not path or path[0] != 'bestiarij' or len(path) < 2:
            continue
        title = art['title'].strip()
        if not title or norm(title).startswith('категория'):
            continue
        url = section_url(ov, 'bestiary', path[1], art['alias'])
        add(Item(title, 'bestiary', url, aliases_for(title), source='dump',
                 id_='bestiary:%s' % art['alias']))

    # --- происхождения: статьи старого сайта, дубли по названию схлопываем
    origins = {}
    for art in dump.articles(published_only=True):
        path = dump.category_path(art['catid'])
        if path[:1] != ['proiskhozhdeniya']:
            continue
        title = art['title'].strip()
        if not title:
            continue
        cur = origins.get(norm(title))
        # из двух статей-дублей берём ту, у которой алиас короче (канонический)
        if cur is None or len(art['alias']) < len(cur['alias']):
            origins[norm(title)] = art
    for key, art in origins.items():
        url = section_url(ov, 'origin', art['alias'])
        add(Item(art['title'].strip(), 'origin', url, aliases_for(art['title']),
                 source='dump', id_='origin:%s' % art['alias']))

    # --- ручные предметы (таблицы, валюта, то, чего нет в источниках)
    for rec in ov.get('extra_items') or []:
        name = (rec.get('name') or '').strip()
        if not name:
            continue
        type_ = rec.get('type') or 'item'
        url = rec.get('url')
        if url is None and rec.get('url') != '':
            url = section_url(ov, type_, slugify(name)) if not rec.get('no_url') else None
        if rec.get('url') == '':
            url = None
        aliases = list(rec.get('aliases') or []) + aliases_for(name)
        add(Item(name, type_, url, aliases, note=rec.get('note') or '',
                 countable=rec.get('countable'), source='overrides',
                 id_=rec.get('id')))

    # --- адреса из базы сайта перекрывают всё сочинённое
    unmatched = apply_site(items, site) if site else []
    return items, unmatched


def site_prefixes(site):
    """Префикс SEF для каждой категории — правило Joomla: пункт меню + путь.

    Возвращает {catid: '/путь'} и {article_id: '/путь'} для материалов,
    у которых есть свой пункт меню.
    """
    cats = {}
    for c in site.get('categories') or []:
        try:
            cats[int(c['id'])] = c
        except (KeyError, TypeError, ValueError):
            continue

    def cat_chain(cid):
        chain = []
        guard = set()
        while cid in cats and cid not in guard:
            guard.add(cid)
            chain.append(cats[cid])
            cid = int(cats[cid].get('parent_id') or 0)
        return list(reversed(chain))

    def link_param(link, name):
        m = re.search(r'[?&]%s=(\d+)' % name, link or '')
        return int(m.group(1)) if m else None

    # пункт меню → категория / материал
    cat_menu = {}
    art_menu = {}
    for m in site.get('menu') or []:
        if str(m.get('published')) not in ('1', 'True', 'true'):
            continue
        link = m.get('link') or ''
        if 'option=com_content' not in link:
            continue
        path = (m.get('path') or m.get('alias') or '').strip('/')
        if not path:
            continue
        if 'view=category' in link:
            cid = link_param(link, 'id')
            if cid:
                cat_menu.setdefault(cid, path)
        elif 'view=article' in link:
            aid = link_param(link, 'id')
            if aid:
                art_menu.setdefault(aid, path)

    prefixes = {}
    for cid in cats:
        chain = cat_chain(cid)
        prefix = None
        for i, c in enumerate(chain):
            try:
                cid_ = int(c['id'])
            except (KeyError, TypeError, ValueError):
                continue
            if cid_ in cat_menu:
                tail = [x.get('alias') for x in chain[i + 1:]]
                prefix = '/' + '/'.join([cat_menu[cid_]] + [t for t in tail if t])
                break
        if prefix is None:
            aliases = [c.get('alias') for c in chain if c.get('alias')]
            prefix = '/' + '/'.join(aliases) if aliases else ''
        prefixes[cid] = prefix
    return prefixes, art_menu


def apply_site(items, site):
    """Подставить реальные адреса из базы сайта (и снять сочинённые).

    Только ОПУБЛИКОВАННЫЕ материалы (state = 1): черновик не должен стать
    ссылкой. Возвращает список заголовков сайта, которым не нашлось предмета
    (кандидаты в индекс или в алиасы).
    """
    prefixes, art_menu = site_prefixes(site)
    by_title = {}
    by_alias = {}
    site_titles = {}
    for a in site.get('articles') or []:
        if str(a.get('state')) != '1':                # 1 — опубликован
            continue
        site_titles[norm(a.get('title') or '')] = a.get('title') or ''
        t = norm(a.get('title') or '')
        if not t:
            continue
        catid = int(a.get('catid') or 0)
        prefix = prefixes.get(catid) or ''
        alias = a.get('alias') or ''
        url = art_menu.get(int(a.get('id') or 0)) or (prefix + '/' + alias)
        url = re.sub(r'/{2,}', '/', url)
        by_title.setdefault(t, url)
        if alias:
            by_alias.setdefault(alias, url)
    for it in items:
        url = by_title.get(norm(it.name))
        if not url:
            slug = it.url.rsplit('/', 1)[-1] if it.url else ''
            url = by_alias.get(slug) if slug else None
        if url:
            it.url = url
            it.url_source = 'site'
        elif it.url_source == 'composed':
            it.url_source = 'composed'   # раздел закрыт — ссылку включать нельзя
        if it.url is None:
            it.url_source = 'none'
    unmatched = [t for key, t in sorted(site_titles.items())
                 if key not in {norm(x.name) for x in items}]
    return unmatched


# ------------------------------------------------------------------------ формы ---
def add_forms(items, morph, ov):
    """Заполнить item.forms / count_forms; учесть ручные исключения."""
    exclude = {}
    for form, names in (ov.get('exclude_forms') or {}).items():
        exclude.setdefault(norm(form), set()).update(norm(n) for n in names)
        if not names:
            exclude[norm(form)].add('*')
    for it in items:
        # каноничное имя — всегда первая форма: даже если морфология ошиблась,
        # токен {Само название} обязан находиться
        forms = [it.name]
        for f in morph.forms(it.name) + it.forms_extra + it.aliases:
            f = (f or '').strip()
            if f and f not in forms:
                forms.append(f)
        it.forms = forms
        if it.countable:
            it.count_forms = morph.count_forms(it.name)
    return exclude


def build_keys(items, exclude, prefer=None):
    """Плоский словарь «форма → id» + конфликты (одна форма — разные предметы)."""
    buckets = {}
    for it in items:
        for f in it.forms:
            key = norm(f)
            if not key:
                continue
            if key in exclude and ('*' in exclude[key] or norm(it.name) in exclude[key]):
                continue
            buckets.setdefault(key, [])
            if it.id not in buckets[key]:
                buckets[key].append(it.id)
    by_id = {it.id: it for it in items}
    keys = {}
    conflicts = []
    for key, ids in sorted(buckets.items()):
        if len(ids) == 1:
            keys[key] = ids[0]
            continue
        # приоритет: явное предпочтение из overrides → более длинное имя
        prefer = prefer or {}
        chosen = None
        for i in ids:
            it = by_id[i]
            want = prefer.get(norm(it.name))
            if want and want == it.type:
                chosen = it
                break
        if chosen is not None:
            keys[key] = chosen.id
            conflicts.append({'form': key, 'items': ids, 'picked': chosen.id,
                              'reason': 'prefer'})
            continue
        cand = sorted(ids, key=lambda i: -len(by_id[i].name))
        best = by_id[cand[0]]
        second = by_id[cand[1]]
        if len(norm(best.name)) > len(norm(second.name)) + 3:
            keys[key] = best.id          # специфичное имя побеждает
            conflicts.append({'form': key, 'items': ids, 'picked': best.id,
                              'reason': 'specific'})
        else:
            conflicts.append({'form': key, 'items': ids, 'picked': None,
                              'reason': 'ambiguous'})
    return keys, conflicts


def apply_prefer(items, ov):
    """Ручной приоритет при конфликте: {"Супермутант": "bestiary"}."""
    prefer = {norm(k): v for k, v in (ov.get('prefer') or {}).items()}
    for it in items:
        want = prefer.get(norm(it.name))
        if want and want == it.type:
            it.__dict__['_prefer'] = want


# ---------------------------------------------------------------- резолв токена ---
class Resolver(object):
    """Разбор токенов ровно так же, как это сделает плагин (для проверок)."""

    def __init__(self, index, terms):
        self.items = {it['id']: it for it in index['items']}
        self.keys = index['keys']
        self.terms = {norm(k): (k, v) for k, v in (terms or {}).items()}

    def resolve(self, inner):
        """→ (вид, данные): link / planned / term / none."""
        raw = (inner or '').strip()
        if not raw:
            return ('none', None)
        if raw == '/CD':
            return ('cd', None)
        # явный токен: {item:weapon:10-mm-pistolet|10-мм пистолета}
        if ':' in raw and raw.split(':', 1)[0] in ('item', 'weapon', 'armor', 'food',
                                                   'chem', 'drink', 'clothes', 'table'):
            head, _, tail = raw.partition('|')
            ident = head.split(':', 1)[-1] if head.split(':', 1)[0] == 'item' else head
            if ident in self.items:
                return ('link' if self.items[ident]['url'] else 'planned',
                        {'item': self.items[ident], 'text': tail or None})
            return ('none', None)
        key = norm(raw)
        item_id = self.keys.get(key)
        if item_id:
            it = self.items[item_id]
            return ('link' if it['url'] else 'planned', {'item': it, 'text': None})
        if key in self.terms:
            title, tip = self.terms[key]
            return ('term', {'title': title, 'tip': tip})
        return ('none', None)

    def suggest(self, inner, limit=3):
        """Кандидаты для нераспознанного токена (тот же поиск, что --search)."""
        return search(self, inner, limit=limit)


def _score_word(word, it):
    """Насколько ОДНО слово запроса похоже на предмет: (score, почему)."""
    name = norm(it['name'])
    if not word:
        return 0, ''
    if name == word:
        return 95, 'имя'
    if word in [norm(a) for a in it.get('aliases') or []]:
        return 92, 'синоним'
    if word in [norm(f) for f in it.get('forms') or []]:
        return 88, 'словоформа'
    stem = re.sub(r'(ами|ями|ов|ев|ей|ой|ый|ий|ая|ое|ые|ых|ам|ям|ах|ях|ом|ем|у|ю|а|я|ы|и|е|о)$',
                  '', word)
    if len(stem) > 3 and (name.startswith(stem) or (' ' + stem) in name):
        return 70, 'основа'
    if len(word) > 3 and word in name:
        return 65, 'часть имени'
    import difflib
    ratio = difflib.SequenceMatcher(None, word, name).ratio()
    if ratio > 0.78:
        return int(ratio * 60), 'похоже (%.0f%%)' % (ratio * 100)
    return 0, ''


def search(resolver, query, limit=5):
    """Семантический поиск по каталогу.

    Порядок: точная форма токена → имя → синоним → словоформа → основа →
    совпадение по словам (порядок слов и лишние прилагательные не мешают:
    «прогулочная трость» находит «Трость») → похожесть (опечатки).
    """
    q = norm(query)
    if not q:
        return []
    item_id = resolver.keys.get(q)
    items = list(resolver.items.values())
    words = [w for w in q.split(' ') if w]
    scored = []
    for it in items:
        if item_id and it['id'] == item_id:
            scored.append((100.0, 'точная форма', it))
            continue
        scores = [_score_word(w, it) for w in words]
        good = [(s, why) for s, why in scores if s > 0]
        if not good:
            continue
        matched = len(good)
        best, why = max(good)
        if matched == len(words):
            score = best
            if matched > 1:
                why = 'все слова (%s)' % why
        else:
            score = best * (0.62 + 0.38 * matched / float(len(words)))
        if score >= 60:
            scored.append((score, why, it))
    scored.sort(key=lambda x: (-x[0], len(x[2]['name'])))
    return [{'score': int(round(s)), 'why': w, 'item': it} for s, w, it in scored[:limit]]


# ------------------------------------------------------------------- экспорт ---
def export_plugin_keys(items, keys, morph_ok):
    """Компактный файл для плагина; формат — часть контракта, менять осторожно."""
    out_items = {}
    for it in items:
        if it.id not in keys.values() and not it.url:
            continue
        rec = {'n': it.name, 't': it.type}
        if it.url:
            rec['u'] = it.url
        out_items[it.id] = rec
    payload = {
        'schema': 'f2d20.catalog-keys/v1',
        'built': datetime.now().strftime('%Y-%m-%d'),
        'morphology': 'pymorphy3' if morph_ok else 'none',
        'items': out_items,
        'keys': dict(sorted(keys.items())),
    }
    os.makedirs(os.path.dirname(PLUGIN_KEYS), exist_ok=True)
    with open(PLUGIN_KEYS, 'w', encoding='utf-8') as fh:
        json.dump(payload, fh, ensure_ascii=False, separators=(',', ':'), sort_keys=False)
    return payload


def stats(items, keys, conflicts):
    by_type = {}
    for it in items:
        rec = by_type.setdefault(it.type, {'items': 0, 'with_url': 0, 'planned': 0})
        rec['items'] += 1
        if it.url:
            rec['with_url'] += 1
        else:
            rec['planned'] += 1
    return {
        'items': len(items),
        'keys': len(keys),
        'conflicts': len([c for c in conflicts if not c.get('picked')]),
        'by_type': by_type,
    }


def write_report(items, keys, conflicts, unused, st, unresolved, morph_ok, site_used,
                 site_unmatched=None):
    """docs/catalog-index.md — человеческий отчёт + планы по разделам."""
    lines = []
    lines.append('# Индекс каталога: токены `{…}` → ссылки\n')
    lines.append('Собрано: %s · `python3 tools/build_catalog_index.py`\n'
                 % datetime.now().strftime('%d.%m.%Y %H:%M'))
    lines.append('Морфология: %s · адреса из базы сайта: %s\n'
                 % ('pymorphy3 (все падежи)' if morph_ok else
                    '**нет** (только каноничные имена; поставьте `pip install pymorphy3`)',
                    'да' if site_used else 'нет (собранные по правилам, см. `--from-site`)'))
    lines.append('\n## Что связано\n')
    lines.append('| Раздел | Предметов | Со ссылкой | Ждут страницы |')
    lines.append('|---|---|---|---|')
    for type_, rec in sorted(st['by_type'].items(), key=lambda x: -x[1]['items']):
        lines.append('| %s | %d | %d | %d |' % (TYPE_TITLES.get(type_, type_),
                                               rec['items'], rec['with_url'], rec['planned']))
    lines.append('| **всего** | **%d** | **%d** | **%d** |'
                 % (st['items'], sum(r['with_url'] for r in st['by_type'].values()),
                    st['planned'] if 'planned' in st else sum(r['planned'] for r in st['by_type'].values())))
    lines.append('\nСловоформ в словаре: **%d**. Конфликтов «одна форма — разные предметы»: **%d**.\n'
                 % (st['keys'], st['conflicts']))

    if site_used is False:
        lines.append('> Адреса собраны по правилам из `overrides/catalog-index.json` '
                     '(раздел `sections`). Перед включением ссылок на живом сайте выполните '
                     '`python3 tools/build_catalog_index.py --from-site` — реальные адреса '
                     'подтянутся из базы, а страницы, которых нет, получат «ждут страницы».\n')

    lines.append('\n## Токены в статьях\n')
    if unresolved:
        lines.append('Не распознаны (ни предмет, ни подсказка): **%d**\n' % len(unresolved))
        lines.append('| Токен | Где встречается | Похоже на |')
        lines.append('|---|---|---|')
        for rec in unresolved[:60]:
            sug = rec.get('suggest') or []
            hint = '; '.join('«%s» → %s' % (s['item']['name'],
                                            s['item']['url'] or 'ждёт страницы')
                             for s in sug[:2]) or '—'
            lines.append('| `{%s}` | %s | %s |' % (rec['token'], rec['where'], hint))
        if len(unresolved) > 60:
            lines.append('| … | ещё %d | см. `out/catalog-index-report.json` |'
                         % (len(unresolved) - 60))
    else:
        lines.append('Все токены распознаны.\n')
    if unused:
        lines.append('\nПропущено по списку `ignore_tokens` (служебные `{}` старого SPPB): %d.\n'
                     % len(unused))

    ambiguous = [c for c in conflicts if not c.get('picked')]
    if ambiguous:
        lines.append('\n## Конфликты: форма ведёт к разным предметам\n')
        lines.append('Решаются в `overrides/catalog-index.json`: `exclude_forms` (убрать форму) '
                     'или `prefer` (выбрать раздел). Пока токен не линкуется.\n')
        lines.append('| Форма | Кандидаты |')
        lines.append('|---|---|')
        by_id = {it.id: it for it in items}
        for c in ambiguous[:40]:
            names = ', '.join('«%s» (%s)' % (by_id[i].name, TYPE_TITLES.get(by_id[i].type, by_id[i].type))
                              for i in c['items'][:4] if i in by_id)
            lines.append('| `%s` | %s |' % (c['form'], names))

    lines.append('\n## Ждут страниц\n')
    lines.append('Токен уже узнаётся и не ломает текст, но ссылкой станет после публикации '
                 'страницы: раздел помечен `published: false` в `overrides/catalog-index.json` '
                 '(или страницы нет в базе сайта). Это же — план наполнения.\n')
    planned = [it for it in items if not it.url]
    by_type = {}
    for it in planned:
        by_type.setdefault(it.type, []).append(it)
    for type_, recs in sorted(by_type.items(), key=lambda x: -len(x[1])):
        names = ', '.join(it.name for it in recs[:14])
        more = '' if len(recs) <= 14 else ' … ещё %d' % (len(recs) - 14)
        lines.append('- **%s** (%d): %s%s' % (TYPE_TITLES.get(type_, type_),
                                              len(recs), names, more))

    if site_unmatched:
        lines.append('\n## Страницы сайта без предмета в индексе\n')
        lines.append('Опубликованные материалы, которым не нашлось предмета: либо это не каталог '
                     '(новости, статьи правил), либо предмет надо добавить/дать синоним.\n')
        for title in site_unmatched[:40]:
            lines.append('- %s' % title)
        if len(site_unmatched) > 40:
            lines.append('- … ещё %d (см. `out/catalog-index-report.json`)'
                         % (len(site_unmatched) - 40))

    lines.append('\n## Как пользоваться\n')
    lines.append('1. Ищем предмет: `python3 tools/build_catalog_index.py --search "трость"` '
                 '(или студия: `python3 tools/build_token_studio.py`, файл `out/token-studio.html`).')
    lines.append('2. В статье пишем `{%s}` — плагин сам сделает ссылку; падеж любой, '
                 'текст сохраняется как написан.' % 'Трость')
    lines.append('3. Новый предмет/синоним/раздел — правка `overrides/catalog-index.json`, '
                 'пересборка, `tools/deploy_plugin.sh`.')
    lines.append('4. Проверка перед публикацией: `--check` (что не распозналось) и '
                 '`--verify` (что отдаёт не 200).')
    with open(REPORT_MD, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines) + '\n')
    return REPORT_MD


# --------------------------------------------------------------------- проверки ---
ASCII_TOKEN = re.compile(r'^[\x20-\x7e]+$')


def _service_token(inner):
    """Служебный {}: только ASCII (CSS, JSON, счётчики SPPB), не текст статьи."""
    return bool(ASCII_TOKEN.match(inner or ''))


def corpus_tokens(dump, ov):
    """Все токены в статьях: (токен, где встречается)."""
    ignore = {norm(t) for t in (ov.get('ignore_tokens') or [])}
    found = {}
    for art in dump.articles():
        body = plain_text(art['introtext'] + ' ' + art['fulltext'])
        for kind, inner, _ in find_tokens(body):
            if kind != 'brace' or _service_token(inner):
                continue
            if norm(inner) in ignore:
                continue
            found.setdefault(inner, set()).add(art['title'][:40])
    # + старые SPPB-страницы (тексты хранятся в JSON)
    for rec in dump.records('jos_sppagebuilder'):
        try:
            data = json.loads(rec.get('content') or '[]')
        except ValueError:
            continue
        texts = []

        def walk(node):
            if isinstance(node, str):
                texts.append(node)
            elif isinstance(node, list):
                for x in node:
                    walk(x)
            elif isinstance(node, dict):
                for k, v in node.items():
                    k = str(k).lower()
                    if 'css' in k or 'style' in k or k in ('attribs', 'og_image',
                                                           'og_description'):
                        continue
                    walk(v)

        walk(data)
        body = plain_text(' '.join(texts))
        for kind, inner, _ in find_tokens(body):
            if kind != 'brace' or _service_token(inner) or norm(inner) in ignore:
                continue
            found.setdefault(inner, set()).add('SPPB: ' + (rec.get('title') or '')[:30])
    return found


def check_tokens(dump, ov, resolver):
    found = corpus_tokens(dump, ov)
    rows = []
    counts = {'link': 0, 'planned': 0, 'term': 0, 'none': 0, 'cd': 0}
    for token, where in sorted(found.items(), key=lambda x: x[0].lower()):
        kind, data = resolver.resolve(token)
        counts[kind] = counts.get(kind, 0) + 1
        rec = {'token': token, 'where': ', '.join(sorted(where))[:80], 'kind': kind}
        if kind == 'none':
            rec['suggest'] = resolver.suggest(token, limit=3)
        if kind in ('link', 'planned'):
            rec['item'] = data['item']['name']
            rec['url'] = data['item']['url']
        rows.append(rec)
    return rows, counts


# ---------------------------------------------------------------- HTTP-проверка ---
def verify_urls(items, site_base):
    """Проверить адреса запросом: 200 / 404 / ошибка. Нужен доступ к сайту."""
    import urllib.request
    import urllib.error
    from concurrent.futures import ThreadPoolExecutor

    urls = sorted({it.url for it in items if it.url})
    base = site_base.rstrip('/')

    def probe(url):
        full = base + url
        req = urllib.request.Request(full, method='HEAD',
                                     headers={'User-Agent': 'f2d20-index/1.0'})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return url, r.status
        except urllib.error.HTTPError as e:
            if e.code in (405, 403):        # HEAD не любят — пробуем GET
                try:
                    with urllib.request.urlopen(base + url, timeout=10) as r2:
                        return url, r2.status
                except Exception as e2:
                    return url, getattr(e2, 'code', 'ERR')
            return url, e.code
        except Exception as e:
            return url, getattr(e, 'code', 'ERR')

    out = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for url, status in pool.map(probe, urls):
            out[url] = status
    return out


# ----------------------------------------------------------------------- CLI ---
def cmd_build(args):
    ov = load_overrides()
    cfg = config()
    comp = companion_names(cfg)
    dump = Dump(args.dump)
    site = read_json(args.site_json or SITE_JSON)
    if args.site_json:
        site = read_json(args.site_json)
    if site and not (site.get('articles') or site.get('categories')):
        site = None

    items, site_unmatched = collect(dump, comp, ov, site)
    apply_prefer(items, ov)
    morph = Morph()
    exclude = add_forms(items, morph, ov)
    prefer = {norm(k): v for k, v in (ov.get('prefer') or {}).items()}
    keys, conflicts = build_keys(items, exclude, prefer)
    st = stats(items, keys, conflicts)
    st['planned'] = sum(1 for it in items if not it.url)

    terms = (read_json(TERMS, {}) or {}).get('terms') or {}
    index = {
        'schema': 'f2d20.catalog-index/v1',
        'built': datetime.now().isoformat(timespec='seconds'),
        'sources': {'companion': bool(comp.get('repo')),
                    'weapons_dump': os.path.exists(WEAPONS_DUMP),
                    'site': bool(site)},
        'items': [it.as_dict() for it in items],
        'keys': dict(sorted(keys.items())),
        'conflicts': conflicts,
        'stats': st,
    }
    os.makedirs(os.path.dirname(INDEX_JSON), exist_ok=True)
    with open(INDEX_JSON, 'w', encoding='utf-8') as fh:
        json.dump(index, fh, ensure_ascii=False, indent=1)
    payload = export_plugin_keys(items, keys, morph.ok)

    resolver = Resolver(index, terms)
    rows, counts = check_tokens(dump, ov, resolver)
    unresolved = [r for r in rows if r['kind'] == 'none']
    ignore = {norm(t) for t in (ov.get('ignore_tokens') or [])}
    unused = sorted({t for t in corpus_tokens(dump, {}) if norm(t) in ignore})
    report = write_report(items, keys, conflicts, unused, st, unresolved, morph.ok,
                          bool(site), site_unmatched)
    os.makedirs(os.path.dirname(REPORT_JSON), exist_ok=True)
    with open(REPORT_JSON, 'w', encoding='utf-8') as fh:
        json.dump({'built': index['built'], 'stats': st,
                   'tokens': rows, 'counts': counts,
                   'conflicts': conflicts,
                   'site_unmatched': site_unmatched,
                   'planned': [{'name': it.name, 'type': it.type, 'note': it.note}
                               for it in items if not it.url]},
                  fh, ensure_ascii=False, indent=1)

    print('индекс: %s' % INDEX_JSON)
    print('плагин: %s (%d словоформ, %d предметов)'
          % (PLUGIN_KEYS, len(payload['keys']), len(payload['items'])))
    print('отчёт:  %s' % report)
    print('токены в статьях: ссылка %d · ждут страницы %d · подсказка %d · не распознано %d'
          % (counts.get('link', 0), counts.get('planned', 0),
             counts.get('term', 0), counts.get('none', 0)))
    if not morph.ok:
        print('ВНИМАНИЕ: pymorphy3 не установлен — падежи не индексируются '
              '(pip install pymorphy3).')
    if not site:
        print('адреса собраны по правилам; проверить/уточнить: --from-site '
              '(база сайта) и --verify (HTTP).')
    return 0


def cmd_search(args):
    index = read_json(INDEX_JSON)
    if not index:
        sys.exit('сначала соберите индекс: python3 tools/build_catalog_index.py')
    terms = (read_json(TERMS, {}) or {}).get('terms') or {}
    resolver = Resolver(index, terms)
    query = ' '.join(args.search)
    found = search(resolver, query, limit=args.limit)
    if not found:
        print('ничего не найдено: «%s»' % query)
        print('проверьте написание или добавьте алиас в overrides/catalog-index.json')
        return 1
    print('запрос: «%s»' % query)
    for rec in found:
        it = rec['item']
        print('\n  %-42s %-14s %s' % (it['name'], TYPE_TITLES.get(it['type'], it['type']),
                                      '— ' + it['url'] if it['url'] else '— ждёт страницы'))
        print('     совпадение: %s (score %d)' % (rec['why'], rec['score']))
        if it.get('aliases'):
            print('     синонимы: %s' % ', '.join(it['aliases'][:6]))
        if it.get('forms'):
            print('     токен: {%s}  ·  формы: %s'
                  % (it['name'], ', '.join(it['forms'][:6])))
        print('     id: %s' % it['id'])
    return 0


def cmd_render(args):
    index = read_json(INDEX_JSON)
    if not index:
        sys.exit('сначала соберите индекс: python3 tools/build_catalog_index.py')
    terms = (read_json(TERMS, {}) or {}).get('terms') or {}
    resolver = Resolver(index, terms)
    html = sys.stdin.read() if args.render == '-' else open(args.render, encoding='utf-8').read()
    out, misses, planned = render_html(html, resolver, unknown=args.unknown)
    sys.stdout.write(out)
    if planned:
        sys.stderr.write('\nждёт страницы (пока без ссылки): %s\n'
                         % ', '.join('{%s}' % m for m in sorted(set(planned))))
    if misses:
        sys.stderr.write('\nне распознано: %s\n'
                         % ', '.join('{%s}' % m for m in sorted(set(misses))))
    return 0


TOKEN_HTML = re.compile(r'\{([^{}]{1,60})\}')


def render_html(html, resolver, unknown='text'):
    """Упрощённый рендер токенов: как плагин, но без состояния Joomla.

    Возвращает (html, misses, planned): «не распознано» и «ждёт страницы» —
    разные вещи: второе не ошибка, ссылка появится после публикации раздела.
    """
    misses = []
    planned = []
    out = []
    pos = 0
    in_link = 0
    for m in re.finditer(r'<(/?)([a-zA-Z][a-zA-Z0-9]*)\b[^>]*>|\{([^{}]{1,60})\}', html):
        out.append(html[pos:m.start()])
        pos = m.end()
        if m.group(3) is not None:
            inner = m.group(3).strip()
            if in_link:                     # внутри готовой ссылки не вмешиваемся
                out.append(inner)
                continue
            kind, data = resolver.resolve(inner)
            if kind == 'cd':
                out.append('<img src="/images/CD.png" class="cd-icon" alt="Боевой кубик">')
            elif kind in ('link', 'planned'):
                it = data['item']
                text = data.get('text') or inner
                if kind == 'link' and not in_link:
                    out.append('<a class="f2-tok" href="%s">%s</a>' % (it['url'], text))
                else:
                    out.append(text)
                    if kind == 'planned':
                        planned.append(inner)
            elif kind == 'term':
                out.append('<span class="dotted-tooltip">«%s»<span class="tooltip-text">%s'
                           '</span></span>' % (data['title'], escape_html(data['tip'])))
            else:
                misses.append(inner)
                if unknown == 'keep':
                    out.append(m.group(0))
                elif unknown == 'mark':
                    out.append('<span class="f2-miss" title="токен не найден">%s</span>' % inner)
                else:
                    out.append(inner)
        else:
            tag = m.group(0)
            low = tag.lower()
            if m.group(1) == '/':
                if m.group(2).lower() == 'a' and in_link:
                    in_link -= 1
            elif m.group(2).lower() == 'a':
                in_link += 1
            if low.startswith('<style') or low.startswith('<script'):
                # содержимое не трогаем до закрывающего тега
                close = re.search(r'</(style|script)>', html[pos:], re.I)
                if close:
                    out.append(html[m.start():pos + close.end()])
                    pos += close.end()
                    continue
            out.append(tag)
    out.append(html[pos:])
    return ''.join(out), misses, planned


def escape_html(text):
    return (text or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def cmd_check(args):
    ov = load_overrides()
    index = read_json(INDEX_JSON)
    if not index:
        sys.exit('сначала соберите индекс: python3 tools/build_catalog_index.py')
    terms = (read_json(TERMS, {}) or {}).get('terms') or {}
    dump = Dump(args.dump)
    rows, counts = check_tokens(dump, ov, Resolver(index, terms))
    print('токенов {…} в статьях: %d' % len(rows))
    print('  ссылка: %d · ждут страницы: %d · подсказка: %d · НЕ РАСПОЗНАНО: %d'
          % (counts.get('link', 0), counts.get('planned', 0),
             counts.get('term', 0), counts.get('none', 0)))
    for r in rows:
        if r['kind'] == 'none':
            sug = r.get('suggest') or []
            hint = ' | '.join('«%s»' % s['item']['name'] for s in sug[:3])
            print('\n  {%s}  (%s)' % (r['token'], r['where']))
            print('     похоже: %s' % (hint or '—'))
    return 0 if not counts.get('none') else 2


def cmd_from_site(args):
    php = os.path.join(TOOLS, 'dump_site_catalog.php')
    server = os.path.join(TOOLS, 'server.sh')
    root = args.site_root or os.environ.get('SITE_ROOT') or '/home/c54016/fallout2d20.na4u.ru/www'
    if not os.path.isfile(php):
        sys.exit('нет %s' % php)
    subprocess.run([server, 'put', php, '/tmp/dump_site_catalog.php'], check=True)
    res = subprocess.run([server, 'ssh',
                          'php /tmp/dump_site_catalog.php %s' % root],
                         check=True, capture_output=True, text=True)
    try:
        data = json.loads(res.stdout)
    except ValueError:
        sys.exit('ответ сайта — не JSON:\n%s\n%s' % (res.stdout[:500], res.stderr[:500]))
    os.makedirs(os.path.dirname(SITE_JSON), exist_ok=True)
    with open(SITE_JSON, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False)
    print('%s — категорий %d, пунктов меню %d, материалов %d'
          % (SITE_JSON, len(data.get('categories') or []),
             len(data.get('menu') or []), len(data.get('articles') or [])))
    print('теперь пересоберите индекс: python3 tools/build_catalog_index.py')
    return 0


def cmd_verify(args):
    index = read_json(INDEX_JSON)
    if not index:
        sys.exit('сначала соберите индекс: python3 tools/build_catalog_index.py')
    base = args.site or os.environ.get('F2D20_SITE') or config().get('site') \
        or 'https://fallout2d20.na4u.ru'
    items = index['items']
    urls = verify_urls(items, base)
    bad = {u: s for u, s in urls.items() if s != 200}
    out = os.path.join(ROOT, 'out', 'catalog-url-check.json')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as fh:
        json.dump({'base': base, 'checked': len(urls), 'bad': bad, 'all': urls},
                  fh, ensure_ascii=False, indent=1)
    print('проверено адресов: %d, не 200: %d' % (len(urls), len(bad)))
    for u, s in list(bad.items())[:30]:
        print('  %-3s %s' % (s, u))
    print('отчёт: %s' % out)
    return 0 if not bad else 2


def cmd_stats(args):
    index = read_json(INDEX_JSON)
    if not index:
        sys.exit('индекс не собран')
    st = index['stats']
    print('предметов: %d · словоформ: %d · конфликтов: %d · ждут страниц: %d'
          % (st['items'], st['keys'], st['conflicts'], st.get('planned', 0)))
    for type_, rec in sorted(st['by_type'].items(), key=lambda x: -x[1]['items']):
        print('  %-14s %4d  (со ссылкой %d, ждут %d)'
              % (type_, rec['items'], rec['with_url'], rec['planned']))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Индекс каталога: {Токен} → ссылка (для плагина plg_content_f2d20).')
    ap.add_argument('--dump', help='дамп старого сайта (по умолчанию в корне)')
    ap.add_argument('--site-json', help='выгрузка базы сайта (datacache/site-catalog.json)')
    ap.add_argument('--search', nargs='+', metavar='СЛОВО',
                    help='семантический поиск по каталогу')
    ap.add_argument('--limit', type=int, default=5, help='сколько результатов (--search)')
    ap.add_argument('--check', action='store_true', help='проверить токены в статьях')
    ap.add_argument('--render', metavar='FILE', help='прогнать HTML как плагин (- = stdin)')
    ap.add_argument('--unknown', choices=('text', 'keep', 'mark'), default='mark',
                    help='что делать с нераспознанным токеном (как у плагина)')
    ap.add_argument('--from-site', action='store_true', help='выгрузить адреса из базы сайта')
    ap.add_argument('--site-root', help='путь к сайту на сервере (--from-site)')
    ap.add_argument('--verify', action='store_true', help='проверить адреса по HTTP')
    ap.add_argument('--site', help='базовый адрес сайта для --verify')
    ap.add_argument('--stats', action='store_true', help='сводка по индексу')
    args = ap.parse_args(argv)

    if args.from_site:
        return cmd_from_site(args)
    if args.verify:
        return cmd_verify(args)
    if args.search:
        return cmd_search(args)
    if args.check:
        return cmd_check(args)
    if args.render:
        return cmd_render(args)
    if args.stats:
        return cmd_stats(args)
    return cmd_build(args)


if __name__ == '__main__':
    sys.exit(main())
