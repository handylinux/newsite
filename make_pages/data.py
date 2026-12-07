# -*- coding: utf-8 -*-
"""
data.py — загрузка данных companion-репозитория (fallout-2d20-site) и
overrides-файлов (наши дополнения: русские таблицы со старого сайта,
моды из книги и т.п.).

Путь к репозиторию: config.json -> "repo_dir", либо env F2D20_REPO.
Имена/тексты — i18n ru-RU из companion; терминология: поле hp = ПРОЧНОСТЬ
(в каталоге слово «здоровье»/«ОЗ» не используется — см. docs/standard.md).
"""
import json
import os
import re

AREA_TITLES = {'Head': 'ШЛЕМ', 'Body': 'ТЕЛО', 'Hand': 'РУКИ', 'Leg': 'НОГИ'}
AREA_ORDER = ['Head', 'Body', 'Hand', 'Leg']
RU_AREA = {'шлем': 'Head', 'тело': 'Body', 'рука': 'Hand', 'нога': 'Leg',
           'голова': 'Head'}

# Терминология каталога: «ОЗ» в исходных текстах -> ПРОЧНОСТЬ.
_TERM_RE = re.compile(r'\bОЗ\b')

def term_fix(text):
    return _TERM_RE.sub('ПРОЧНОСТЬ', text)


class Config(dict):
    @property
    def repo_dir(self):
        cand = self.get('repo_dir') or os.environ.get('F2D20_REPO') or '/tmp/f2d20'
        if os.path.isdir(cand):
            return cand
        # конфиг-пример или несуществующий путь: пробуем env и типовые места
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for alt in (os.environ.get('F2D20_REPO'), '/tmp/f2d20',
                    os.path.join(root, '..', 'fallout-2d20-site'),
                    os.path.join(root, 'fallout-2d20-site')):
            if alt and os.path.isdir(alt):
                return alt
        return cand  # как есть — ошибка будет с внятным путём

    @property
    def images_base(self):
        return self.get('images_base', 'images/armor')

    def cat_id(self, kind):
        return (self.get('categories') or {}).get(kind)


def load_config(path=None):
    for p in ([path] if path else ['config.json', 'config.example.json']):
        if os.path.exists(p):
            with open(p, encoding='utf-8') as f:
                return Config(json.load(f))
    return Config({})


def jload(repo_dir, rel):
    return json.load(open(os.path.join(repo_dir, rel), encoding='utf-8'))


def load_companion(cfg):
    """Словарь данных companion + i18n ru-RU (броня, силовая броня, моды)."""
    rd = cfg.repo_dir
    d = {
        'armor':       jload(rd, 'data/companion/equipment/armor.json'),
        'power':       jload(rd, 'data/companion/equipment/powerArmor.json'),
        'mods':        jload(rd, 'data/companion/equipment/armor_mods.json'),
        'uniq':        jload(rd, 'data/companion/equipment/uniq_armor_mods.json'),
        'i18n_armor':  jload(rd, 'data/companion/i18n/ru-RU/data/equipment/armor/armor.json')['armor'],
        'i18n_power':  jload(rd, 'data/companion/i18n/ru-RU/data/equipment/armor/powerArmor.json')['powerArmor'],
        'i18n_mods':   jload(rd, 'data/companion/i18n/ru-RU/data/equipment/armor/armor_mods.json'),
        'i18n_uniq':   jload(rd, 'data/companion/i18n/ru-RU/data/equipment/armor/uniq_armor_mods.json'),
    }
    return d


def name_maps(D):
    """(имена частей, {set: (title, {piece_id: name})}, {set: title})"""
    piece, power, sets = {}, {}, {}
    for g in D['i18n_armor']:
        sets[g['categoryKey']] = g['type']
        for it in g['items']:
            piece[it['id']] = it['name']
    for g in D['i18n_power']:
        power[g['categoryKey']] = (g['type'], {it['id']: it['name'] for it in g['items']})
    return piece, power, sets


def load_override(name):
    """overrides/<name>.json — данные сверх companion (x01.json,
    leatherArmor.json, ...). Отсутствие — не ошибка."""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p = os.path.join(here, 'overrides', '%s.json' % name)
    if os.path.exists(p):
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    return None


def image_src(cfg, slug):
    return '%s/%s.png' % (cfg.images_base, slug)

_TR = {'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'yo',
       'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'j', 'к': 'k', 'л': 'l', 'м': 'm',
       'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
       'ф': 'f', 'х': 'kh', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'shch',
       'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya', ' ': '-'}

def slugify(title):
    """Транслит для alias и имени картинки: «Силовая броня X-01» ->
    silovaya-bronya-x-01 (та же схема, что в миграции)."""
    s = ''.join(_TR.get(c, c) for c in title.lower())
    s = re.sub(r'[^a-z0-9-]', '', s)
    return re.sub(r'-{2,}', '-', s).strip('-')
