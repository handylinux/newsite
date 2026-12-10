# -*- coding: utf-8 -*-
"""
data.py — загрузка данных companion-репозитория
(rpg-companios/Fallout-2d20-companion) и overrides-файлов.

Поддерживаются два расклада репозитория (определяется автоматически):
  НОВЫЙ (основной): modules/fallout/data/… + modules/fallout/i18n/ru-RU/data/…
  СТАРЫЙ:           data/companion/equipment/… + data/companion/i18n/…
В новом репозитории есть и данные, и русские переводы, включая качества
(system/qualities.json), эффекты оружия (system/damageEffects.json),
consumables (еда/напитки/препараты/журналы) и одежду. Мини-копия
переводов системных словарей — datacache/ (страховка на случай
недоступности клона; /tmp не переживает перезапуск сессии).

Путь к репозиторию: config.json -> "repo_dir", либо env F2D20_REPO.
Терминология: поле hp = ПРОЧНОСТЬ (в каталоге «здоровье»/«ОЗ» не
используется — исходные тексты с «ОЗ» правит term_fix).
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


def _root_dir():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Config(dict):
    @property
    def repo_dir(self):
        cand = self.get('repo_dir') or os.environ.get('F2D20_REPO') or '/tmp/f2companion'
        if os.path.isdir(cand):
            return cand
        # конфиг-пример или несуществующий путь: пробуем env и типовые места
        root = _root_dir()
        for alt in (os.environ.get('F2D20_REPO'), '/tmp/f2companion', '/tmp/f2d20',
                    os.path.join(root, '..', 'Fallout-2d20-companion'),
                    os.path.join(root, 'Fallout-2d20-companion')):
            if alt and os.path.isdir(alt):
                return alt
        return cand  # как есть — ошибка будет с внятным путём

    @property
    def images_base(self):
        return self.get('images_base', '/images/armor')

    def cat_id(self, kind):
        return (self.get('categories') or {}).get(kind)


def load_config(path=None):
    for p in ([path] if path else ['config.json', 'config.example.json']):
        if os.path.exists(p):
            with open(p, encoding='utf-8') as f:
                return Config(json.load(f))
    return Config({})


def repo_paths(repo_dir):
    """Словарь путей расклада репозитория (новый или старый)."""
    new = os.path.join(repo_dir, 'modules', 'fallout')
    if os.path.isdir(os.path.join(new, 'data', 'equipment')):
        return {'data': os.path.join(new, 'data'),
                'i18n': os.path.join(new, 'i18n', 'ru-RU', 'data'),
                'eq': os.path.join(new, 'data', 'equipment'),
                'eq_i18n': os.path.join(new, 'i18n', 'ru-RU', 'data', 'equipment'),
                'layout': 'new'}
    old = os.path.join(repo_dir, 'data', 'companion')
    if os.path.isdir(os.path.join(old, 'equipment')):
        return {'data': old,
                'i18n': os.path.join(old, 'i18n', 'ru-RU', 'data'),
                'eq': os.path.join(old, 'equipment'),
                'eq_i18n': os.path.join(old, 'i18n', 'ru-RU', 'data', 'equipment'),
                'layout': 'old'}
    raise RuntimeError('%s: не найден расклад companion '
                       '(modules/fallout или data/companion)' % repo_dir)


def jload(repo_dir, rel):
    return json.load(open(os.path.join(repo_dir, rel), encoding='utf-8'))


def _cache(name):
    p = os.path.join(_root_dir(), 'datacache', name)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None


def load_companion(cfg):
    """Словарь данных companion + i18n ru-RU + consumables/clothes."""
    p = repo_paths(cfg.repo_dir)
    d = {
        'armor':        jload(p['eq'], 'armor.json'),
        'power':        jload(p['eq'], 'powerArmor.json'),
        'mods':         jload(p['eq'], 'armor_mods.json'),
        'uniq':         jload(p['eq'], 'uniq_armor_mods.json'),
        'weapons':      jload(p['eq'], 'weapons.json'),
        'weapon_mods':  jload(p['eq'], 'weapon_mods.json'),
        'weapon_slots': jload(p['eq'], 'weapon_mod_slots.json'),
        'i18n_armor':   jload(p['eq_i18n'], 'armor/armor.json')['armor'],
        'i18n_power':   jload(p['eq_i18n'], 'armor/powerArmor.json')['powerArmor'],
        'i18n_mods':    jload(p['eq_i18n'], 'armor/armor_mods.json'),
        'i18n_uniq':    jload(p['eq_i18n'], 'armor/uniq_armor_mods.json'),
        'i18n_weapons': jload(p['eq_i18n'], 'weapons/weapons.json'),
        'i18n_weapon_mods': jload(p['eq_i18n'], 'weapon_mods.json'),
    }
    # системные словари RU (качества/эффекты): из репо, fallback — datacache
    d['qualities_ru'] = _cache('qualities-ru.json')
    d['effects_ru'] = _cache('damageEffects-ru.json')
    try:
        d['qualities_ru'] = jload(p['i18n'], 'system/qualities.json')
    except Exception:
        pass
    try:
        d['effects_ru'] = jload(p['i18n'], 'system/damageEffects.json')
    except Exception:
        pass
    # consumables + одежда — только в новом раскладе (в старом их нет)
    if p['layout'] == 'new':
        for kind in ('food', 'drinks', 'chems', 'magazines'):
            d[kind] = jload(p['data'], 'consumables/%s.json' % kind)
            d['i18n_%s' % kind] = jload(p['i18n'], 'consumables/%s.json' % kind)
        d['clothes'] = jload(p['eq'], 'clothes.json')['clothes']
        d['i18n_clothes'] = jload(p['eq_i18n'], 'armor/clothes.json')['clothes']
    else:
        for kind in ('food', 'drinks', 'chems', 'magazines'):
            try:
                d[kind] = jload(p['data'], 'consumables/%s.json' % kind)
            except Exception:
                d[kind] = None
            d['i18n_%s' % kind] = _cache('consumables-ru/%s.json' % kind)
        d['clothes'] = (_cache('clothes-data.json') or {}).get('clothes')
        d['i18n_clothes'] = (_cache('clothes-ru.json') or {}).get('clothes')
    return d


def quality_effects_ru(D):
    """{id: русское имя} для качеств (quality_*) и эффектов (effect_*)."""
    out = {}
    for lst in (D.get('qualities_ru'), D.get('effects_ru')):
        for x in (lst or []):
            if isinstance(x, dict) and x.get('id') and x.get('name'):
                out[x['id']] = x['name']
    return out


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


def weapon_name(D, wid):
    """Русское имя оружия по id (fallback: id)."""
    for x in D.get('i18n_weapons') or []:
        if x.get('id') == wid and x.get('name'):
            return x['name']
    return wid


def load_override(name):
    """overrides/<name>.json — данные сверх companion (x01.json,
    leatherArmor.json, ...). Отсутствие — не ошибка."""
    p = os.path.join(_root_dir(), 'overrides', '%s.json' % name)
    if os.path.exists(p):
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    return None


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


def image_src(cfg, slug):
    # ведущий слеш обязателен: страницы живут на вложенных URL (/oruzhie/…),
    # относительный src на них ищет файл не в том месте
    return '/%s/%s.png' % (cfg.images_base.lstrip('/'), slug)
