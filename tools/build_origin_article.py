#!/usr/bin/env python3
"""
build_origin_article.py — сборка страницы происхождения из живой статьи Joomla.

Что делает:
  1) тянет статью с сайта (или берёт сохранённое тело из --body);
  2) разбирает SPPB-разметку в структуру: вступление / секции / спойлеры;
  3) рендерит ДВА файла:
       out/origins/<alias>.html   — фрагмент статьи в наших классах (вставлять в Joomla как текст статьи);
       docs/mockups/<alias>.html  — полноценное превью страницы (фон, портрет, catalog.css);
  4) печатает найденные токены {} — их потом вносим в datacache/rereplacer-terms.json.

Запуск:
  python3 tools/build_origin_article.py bos
  python3 tools/build_origin_article.py bos --body /tmp/bos_body.html

Спецификации статей — в ARTICLES ниже. Токены снаряжения задаются вручную
(«wrap»): какие фрагменты текста обернуть в {}, в каком падеже написаны.
"""
import argparse, base64, copy, io, json, os, re, subprocess, sys, html
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SITE = 'https://fallout2d20.na4u.ru'
IMG_CACHE = Path('/tmp/orig-src')

# ---------------------------------------------------------------- спецификации
ARTICLES = {
    'bos': {
        'id': 334,
        'alias': 'posvyashchjonnyj-v-bratstvo-stali',
        'title': 'Посвящённый в Братство Стали',
        'origin': 'Братство Стали',                 # имя в витрине «Происхождения» (для портрета)
        'portrait': 'images/2025/09/05/img_4337.png',
        # возврат утраченного при переносе (старый сайт, статья 2): первое предложение
        # вступления про Марипозу и Роджера Максона
        'text_patches': [
            ('У Братства Стали есть своя мифология',
             'Рожденный из ужасных откровений Марипозы, Роджер Максон сформировал Братство Стали, '
             'чтобы его людям — и, в конечном счете, остальным выжившим в этом новом мире — было '
             'во что верить. У Братства Стали есть своя мифология'),
        ],
        # заголовки секций, которые рендерим как «О происхождении» (первый абзац уходит в шапку)
        'about_title': 'О происхождении',
        # что оборачивать в {} в комплектах: (индекс комплекта, индекс строки) -> [фрагменты]
        'wrap': {
            (0, 0): ['Форма', 'капюшон Братства'],
            (0, 1): ['Боевой нож'],
            (0, 2): ['Лазерный пистолет', '10-мм пистолет'],
            (0, 3): ['Голографические жетоны Братства'],
            (1, 0): ['Броня и шляпа полевого писца Братства'],
            (1, 1): ['Боевой нож'],
            (1, 2): ['Лазерный пистолет', '10-мм пистолет'],
            (1, 3): ['Голографические жетоны Братства'],
        },
    },
    'dikar': {
        'id': 341,
        'alias': 'dikar',
        'title': 'Дикарь',
        'origin': 'ДИКАРЬ',
        'portrait': 'images/2025/04/22/img_4024.png',
        'about_title': 'О происхождении',
        'bold_list_lead': True,      # «Бомбисты: …» — название племени жирным
        'wrap': {
            (0, 0): ['9-мм пистолет', 'боевой нож', 'помповый дробовик'],
            (0, 1): ['Бронежилет', 'боевой брони', 'Боевой брони'],
            (0, 2): ['Мультитул'],
            (0, 3): ['таблице случайной еды'],
            (0, 4): ['таблице случайных напитков'],
            (0, 5): ['Хлама'],
            (1, 0): ['охотничья винтовка', 'Пороховой Бландербасс',
                     'гладкоствольный пистолет', 'гладкоствольный револьвер'],
            (1, 1): ['Крепкая одежда'],
            (1, 2): ['кожаный'],                                   # → {Кожаный} нагрудник: токен на ТИП, детали снаружи
            (1, 3): ['Личная безделушка'],
            (1, 4): ['таблице Диковинок и ценностей'],
            (2, 0): ['Лук', 'мачете', 'боевой нож'],
            (2, 1): ['Охотничье одеяние', 'охотничий капюшон'],
            (2, 2): ['деревянный'],                               # все три детали — один тип
            (2, 3): ['таблице случайной еды'],
            (2, 4): ['таблице случайных напитков'],
        },
    },
    'nkr': {
        'id': None,
        'alias': 'zhitel-nkr',
        'sef': '/origins/zhitel-nkr',
        'title': 'Житель НКР',
        'origin': 'Житель НКР',
        'portrait': 'images/2025/03/29/1c9661c6-bac9-4089-be4a-bf5a4fc09ccc_removalai_preview.png',
        'about_title': 'О происхождении',
        'traits_lead': True,        # «Вы можете выбрать две черты…» уходит в плашку черт
        'wrap': {
            (0, 0): ['Военная форма'],
            (0, 1): ['Армейский шлем'],
            (0, 2): ['Боевой карбин', 'боевой дробовик'],
            (0, 3): ['10-мм пистолет', 'боевой нож'],
            (0, 4): ['таблице "Случайная еда"'],
            (0, 5): ['очищенная вода'],
            (0, 6): ['долларов НКР'],
            (1, 0): ['Жесткая одежда'],
            (1, 1): ['кожаный'],                                  # {Кожаный} нагрудник, {кожаный} наруч, {кожаный} понож
            (1, 2): ['Двуствольный дробовик', 'револьвер .44 калибра'],
            (1, 3): ['Боевой нож', 'пара кастетов'],
            (1, 4): ['Вьючный брамин'],
            (1, 5): ['личная безделушка'],
            (1, 6): ['таблице "Пропитание"'],
            (1, 7): ['таблице "Случайные напитки"'],
            (1, 8): ['Колода карт'],
            (1, 9): ['Долларов НКР'],
            (2, 0): ['Военная форма'],
            (2, 1): ['Армейский шлем'],
            (2, 2): ['Усиленная охотничья винтовка'],
            (2, 3): ['Успокоин'],
            (2, 4): ['Руководства по тайным операциям США'],
        },
    },
    'minitmen': {
        'id': 344,
        'alias': 'minitmen',
        'title': 'Минитмен',
        'origin': 'Минитмен',
        'portrait': 'images/2025/03/29/background-removed-1.png',
        'about_title': 'О происхождении',
        # при переносе статья потеряла первый абзац — возвращаем из старого сайта (статья 126)
        'intro_prepend': [
            '«Защищать людей в любую минуту». Вы принадлежите к уникальной группе выживших '
            'в Содружестве, которые ставят других выше себя. В условиях угрозы со стороны рейдеров, '
            'радиоактивных мутантов и морально разложившихся группировок, кочующих по пустошам, '
            'очередное поселение всегда нуждается в вашей помощи.',
        ],
        # заголовок потерял название черты — возвращаем (старый сайт, статья 126)
        'trait_titles': {'ЧЕРТА': 'Черта: Объеденившись мы выстоим'},
        'wrap': {
            (0, 0): ['Повседневная одежда'],
            (0, 1): ['Обычная шляпа'],
            (0, 2): ['кожаный'],                                  # левый/правый и «либо…либо» — проза, не токен
            (0, 3): ['Лазерный мушкет', 'охотничья винтовка'],
            (0, 4): ['таблице "Случайная еда"'],
            (0, 5): ['личная безделушка'],
            (0, 6): [],                       # 5 крышек — валюта, не токен
            (1, 0): ['Повседневная одежда'],
            (1, 1): ['Армейский шлем'],
            (1, 2): ['металлический'],
            (1, 3): ['Двуствольный дробовик', 'пистолет-пулемет'],
            (1, 4): ['таблице "Случайные препараты"'],
            (1, 5): ['личная безделушка'],
            (1, 6): [],
        },
    },
    'atom': {
        'id': 342,
        'alias': 'ditya-atoma',
        'title': 'Дитя Атома',
        'origin': 'Дитя Атома',
        'portrait': 'images/2025/05/07/img_4113.png',
        'about_title': 'О происхождении',
        # в источнике «радиации 2 кд» — это боевые кубики, приводим к токену сайта
        'text_patches': [('радиации 2 кд', 'радиации 2 {/CD}')],
        'wrap': {
            (0, 0): ['Жесткая одежда'],
            (0, 1): ['Прогулочная трость'],
            (0, 2): ['Гамма-пушка'],
            (0, 3): ['Стимпак'],
            (0, 4): [],                      # 10 крышек — валюта
            (0, 5): ['таблице случайной еды'],
            (1, 0): ['Прочная одежда', 'костюм бродяги'],
            (1, 1): ['Мачете'],
            (1, 2): ['Гамма-пушка'],
            (1, 3): ['Противогаз'],
            (1, 4): ['таблице случайной еды'],
        },
    },
    'vault': {
        'id': 337,
        'alias': 'obitatel-ubezhishcha',
        'title': 'Обитатель убежища',
        'origin': 'Обитатель убежища',
        # портрет из репозитория rpg-companions (канон) — залит в images/origins/
        'portrait': 'images/origins/vault-dweller.png',
        'about_title': 'О происхождении',
        'text_patches': [('убежища,возможно', 'убежища, возможно')],
        'wrap': {
            (0, 0): ['Комбинезон Убежища'],
            (0, 1): ['Фирменная фляга Волт-Тек', 'очищенную воду'],
            (0, 2): ['Пип-Бой'],
            (0, 3): ['Складной нож'],
            (0, 4): ['10-мм пистолет'],
            (0, 5): ['стимпака'],
            (0, 6): [],                      # 10 крышек — валюта
            (1, 0): ['Комбинезон Убежища'],
            (1, 1): ['Броня и шлем охранника Волт-Тек'],
            (1, 2): ['Фирменная фляга Волт-Тек', 'очищенную воду'],
            (1, 3): ['Пип-Бой'],
            (1, 4): ['Дубинка'],
            (1, 5): ['10-мм пистолет'],
            (1, 6): ['стимпак'],
        },
    },
    'gul': {
        'id': 335,
        'alias': 'gul',
        'title': 'Гуль',
        'origin': 'ГУЛЬ',
        # портрет из репозитория rpg-companions (канон)
        'portrait': 'images/origins/ghoul.png',
        'about_title': 'О происхождении',
        'text_patches': [
            # опечатки источника: лишний пробел перед запятой и два слова подряд
            ('препаратов , как обычно', 'препаратов, как обычно'),
            ('Панталоны Рейдерский нагрудник', 'Панталоны, рейдерский нагрудник'),
            ('балонный ключ', 'баллонный ключ'),
        ],
        'wrap': {
            (0, 0): ['Жесткая одежда'],
            (0, 1): ['кожаный'],                       # нагрудник / наруч / понож — один тип
            (0, 2): ['мачете', 'бейсбольная бита', 'баллонный ключ'],
            (0, 3): ['10-мм автоматический пистолет', 'пистолет 44-го калибра',
                     'охотничья винтовка', 'гладкоствольный пистолет'],
            (0, 4): [],                                # 50 крышек — валюта
            (0, 5): [],                                # 15 крышек — валюта
            (1, 0): ['Жесткая одежда'],
            (1, 1): ['нож', 'разводной ключ', 'скалка', 'кастет'],
            (1, 2): ['Гладкоствольный пистолет'],
            (1, 3): ['таблице “Случайная еда“'],
            (1, 4): ['личная безделушка'],
            (1, 5): [],                                # 45 крышек
            (2, 0): ['Костюм бродяги'],
            (2, 1): ['нож', 'разводной ключ', 'скалка', 'кастет'],
            (2, 2): ['Гладкоствольный пистолет'],
            (2, 3): ['Винта', 'Антирадина'],
            (2, 4): ['личная безделушка'],
            (2, 5): [],                                # 30 крышек
            (3, 0): ['Панталоны', 'Рейдерский нагрудник', 'рейдерская броня'],
            (3, 1): ['свинцовая труба', 'бильярдный кий', 'баллонный ключ'],
            (3, 2): ['Гладкоствольный пистолет'],
            (3, 3): ['Винта', 'Антирадина'],
            (3, 4): ['Коктейль Молотова', 'стимпак'],
            (3, 5): [],                                # 15 крышек
            (4, 0): ['Жесткая одежда'],
            (4, 1): ['кожаный'],
            (4, 2): ['Гладкоствольный пистолет'],
            (4, 3): ['личная безделушка'],
            (4, 4): ['таблицам добычи боеприпасов'],
            (4, 5): ['Вьючный брамин'],
            (4, 6): [],                                # 50 крышек
        },
    },
    'sm': {
        'id': 336,
        'alias': 'supermutant',
        'title': 'Супермутант',
        'origin': 'Супермутант',
        # портрет из репозитория rpg-companions (канон)
        'portrait': 'images/origins/super-mutant.png',
        'about_title': 'О происхождении',
        'text_patches': [('Институтом ,', 'Институтом,')],
        'wrap': {
            (0, 0): ['Рейдерская броня'],
            (0, 1): ['Гладкоствольный карабин'],
            (0, 2): ['Бейсбольная бита', 'мачете'],
            (0, 3): ['Личная безделушка'],
            (0, 4): [],                      # 5 крышек — валюта
            (1, 0): ['Рейдерская броня'],
            (1, 1): ['Тяжелый гладкоствольный карабин'],
            (1, 2): ['Дорожный указатель'],
            (1, 3): ['Личная безделушка'],
            (1, 4): [],                      # 5 крышек
        },
    },
    'ten': {
        'id': 343,
        'alias': 'ten',
        'title': 'Тень',
        'origin': 'ТЕНЬ',
        # портрет из репозитория rpg-companions (канон)
        'portrait': 'images/origins/shadow.png',
        'about_title': 'О происхождении',
        'text_patches': [
            ('Стелс-боя ,', 'Стелс-боя,'),
            ('Стелс-бой ,', 'Стелс-бой,'),
        ],
        # один комплект — но оформление каноническое: спойлер .asp на всю ширину
        'single_kit': {'section': 'Комплект снаряжения', 'title': 'Тень'},
        'list_wrap': {
            'Комплект снаряжения': {
                0: ['Лазерная винтовка'],
                1: ['Бампер-меч'],
                2: ['рейдерской брони'],
                3: ['Стелс-бой'],
                4: ['таблице случайной еды'],
                5: ['таблице случайных напитков'],
            },
        },
        'wrap': {},
    },
    'handy': {
        'id': 338,
        'alias': 'mister-pomoshchnik',
        'title': 'Мистер Помощник',
        'origin': 'Мистер Помощник',
        # портрет из репозитория rpg-companions (канон)
        'portrait': 'images/origins/portraits/mister-pomoshchnik.png',
        'about_title': 'О происхождении',
        'wrap': {
            (0, 0): ['манипулятора', 'огнемёта', 'циркулярной пилы'],
            (0, 1): ['Стандартная обшивка'],
            (0, 2): ['Комплект для ремонта роботов'],
            (0, 3): ['Встроенный бойлер'],
            (0, 4): [],                                # 10 крышек
            (1, 0): ['10-мм автоматического пистолета', 'циркулярной пилы', 'лазерного резака'],
            (1, 1): ['Обшивка для Мистера Храбреца'],
            (1, 2): ['Модуль разведывательных сенсоров'],
            (1, 3): [],                                # 10 крышек
            (2, 0): ['манипулятора', 'огнемета'],
            (2, 1): ['Стандартная обшивка'],
            (2, 2): ['Модуль поведенческого анализа'],
            (2, 3): ['Модуль обнаружения опасности'],
            (2, 4): [],                                # 10 крышек
            (3, 0): ['манипулятора', 'циркулярной пилы'],
            (3, 1): ['Стандартная обшивка'],
            (3, 2): ['Стимпак'],
            (3, 3): ['Модуль диагностики'],
            (3, 4): [],                                # 10 крышек
            (4, 0): ['манипуляторов', 'циркулярной пилы', 'лазерного излучателя'],
            (4, 1): ['Стандартная обшивка'],
            (4, 2): ['мешок удобрений'],
            (4, 3): ['мутафрукта'],
            (4, 4): [],                                # 25 крышек
        },
        # таблица «Оснащение для манипуляторов»: название в первой колонке — токен
        'table_wrap': {
            'Оснащение для манипуляторов': {
                (0, 0, 0): ['10-мм Автоматический Пистолет'],
                (0, 1, 0): ['Циркулярная пила'],
                (0, 2, 0): ['Огнемёт'],
                (0, 3, 0): ['Лазерный резак'],
                (0, 4, 0): ['Манипулятор'],
            },
        },
    },
    'protektron': {
        'id': 209,
        'alias': 'protektron',
        'title': 'Протектрон',
        'origin': 'Протектрон',
        'portrait': 'images/origins/portraits/protektron.png',
        'about_title': 'О происхождении',
        'lead_sentences': 1,
        # источник — страница конструктора старого сайта (SPPB 362 / статья 438):
        # вступление, черта «Защитить или уничтожить», таблица оснащения манипуляторов,
        # шесть комплектов (PWA: protectron_*). Портрет — из репозитория приложения.
        'trait_titles': {
            'Черта: Защитить или уничтожить.': 'Черта: Защитить или уничтожить',
        },
        'text_patches': [
            ('“Омычки“', '“Отмычки“'),
            ('10 Крышек', '10 крышек'),
            ('1 Идеально сохранившейся пирог', '1 идеально сохранившийся пирог'),
            ('аллюминиевая', 'алюминиевая'),
            ('физиечского', 'физического'),
            ('нового Нюкатрона', 'нового Нюка-трона'),
            ('по таблице Случайные диковины и ценности',
             'по {таблице «Случайные диковины и ценности»}'),
        ],
        'table_wrap': {
            'Оснащение для манипуляторов': {
                (0, 0, 0): ['Манипуляторы'],
                (0, 1, 0): ['Криораспылитель'],
                (0, 2, 0): ['Самоуничтожение'],
                (0, 3, 0): ['Руки-Шокеры'],
            },
        },
        'wrap': {
            # ПРОТЕКТРОН
            (0, 0): ['Стандартная обшивка'],
            (0, 1): ['Манипуляторы'],
            (0, 3): ['Энергоячейки'],
            (0, 4): ['Разведсенсоры'],
            (0, 5): ['Модуль обнаружения опасностей'],
            (0, 6): ['Ремкомплект для роботов'],
            # МЕДИК
            (1, 0): ['Стандартная обшивка'],
            (1, 1): ['Руки-Шокеры'],
            (1, 2): ['Диагностический модуль'],
            (1, 3): ['Стимпака'],
            (1, 4): ['Антирадин'],
            # ПОЖАРНЫЙ
            (2, 0): ['Стандартная обшивка'],
            (2, 1): ['Криораспылитель'],
            (2, 2): ['Криокапсулы'],
            (2, 3): ['Топор'],
            (2, 4): ['Модуль обнаружения опасностей', 'массив сенсоров'],
            (2, 5): ['Стимпак'],
            # НЮКА-ТРОН
            (3, 0): ['Стандартная обшивка'],
            (3, 1): ['Манипулятор'],
            (3, 2): ['Модуль поведенческого анализа', 'встроенный бойлер'],
            (3, 4): ['Нюка-Колы', 'Вишневых Нюка-Колы'],
            # РАБОЧИЙ
            (4, 0): ['Заводская броня'],
            (4, 1): ['Манипулятор'],
            (4, 3): ['Модуль обнаружения опасностей', 'массив сенсоров'],
            (4, 4): ['Ремкомплект для роботов'],
            # МОДЕЛЬ X
            (5, 0): ['Стандартная обшивка'],
            (5, 1): ['Манипуляторы'],
            (5, 2): ['Заводская броня', 'модуль поведенческого анализа', 'диагностический модуль',
                     'модуль хакинга', 'модуль обнаружения опасностей'],
            (5, 3): ['Радиационные катушки', 'разведсенсоры', 'массив сенсоров'],
            (5, 5): ['ремкомплект для роботов'],
        },
    },
    'oskolok': {
        'id': 346,
        'alias': 'oskolok-anklava',
        'title': 'Осколок Анклава',
        'origin': 'Осколок Анклава',
        'portrait': 'images/origins/portraits/oskolok-anklava.png',
        'about_title': 'О происхождении',
        'lead_sentences': 1,
        # источник — страница конструктора старого сайта (SPPB 386 / статья 461):
        # вступление, черта «Скрытный и преследуемый», два комплекта (PWA: enclave_*),
        # таблица случайной добычи D20
        'trait_titles': {
            'Черта: Скрытный и преследуемый.': 'Черта: Скрытный и преследуемый',
        },
        'text_patches': [
            ('на 8+4 выстрелов', 'на 8+4 {/CD} выстрелов'),
        ],
        'wrap': {
            # БЫВШИЙ УЧЁНЫЙ
            (0, 0): ['Лабораторный халат', 'противогаз'],
            # БЫВШИЙ СОЛДАТ
            (1, 0): ['Военная униформа', 'нагрудник боевой брони'],
        },
    },
    'robomozg': {
        'id': 345,
        'alias': 'robomozg',
        'title': 'Робомозг',
        'origin': 'Робомозг',
        'portrait': 'images/origins/portraits/robomozg.png',
        'about_title': 'О происхождении',
        'lead_sentences': 1,
        # источник — страница конструктора старого сайта (SPPB 361 / статья 437):
        # вступление, черта «Робот с мозгами», три комплекта (по PWA: robobrain_*)
        'text_patches': [
            ('{/CD патронов', '{/CD} патронов'),      # в источнике потеряна закрывающая скобка
            ('по таблице Случайные диковинки и ценности',
             'по {таблице «Случайные диковинки и ценности»}'),
        ],
        'wrap': {
            # СЕРВОМЕХАНИЗМЫ
            (0, 0): ['Гипнотрон'],
            (0, 2): ['Дымовой манипулятор'],
            (0, 3): ['Энергоячейки'],
            (0, 4): ['Ремплекта для роботов', 'Ремкомплекта для роботов'],
            (0, 6): ['личная безделушка'],
            # МОДЕЛЬ АРМИИ США
            (1, 0): ['Гипнотрон'],
            (1, 1): ['Дымовых манипулятора'],
            (1, 2): ['Ядерная батарея'],
            (1, 3): ['Боевой карабин'],
            (1, 4): ['Заводская броня'],
            # НЕОРДИНАРНАЯ ЛИЧНОСТЬ
            (2, 0): ['Гипнотрон'],
            (2, 1): ['дымовой манипулятор'],
            (2, 2): ['Ядерная батарея', 'топливо для огнемета'],
            (2, 3): ['личные безделушки'],
        },
    },
    'vyzhivshij': {
        'id': 333,
        'alias': 'vyzhivshij',
        'title': 'Выживший',
        'origin': 'Выживший',
        'portrait': 'images/origins/portraits/vyzhivshij.png',
        'about_title': 'О происхождении',
        'lead_sentences': 1,
        # Источник — страница конструктора старого сайта (SPPB-страница 77 / статья 177):
        # вступление, ДВА набора черт (Выживший и житель НКР — можно брать из обоих),
        # пять комплектов. Названия панелей там есть, ссылки на предметы превращаются в токены.
        'trait_titles': {
            'ЧЕРТЫ ВЫЖИВШЕГО': 'Черты Выжившего',
            'ЧЕРТЫ ЖИТЕЛЯ НКР': 'Черты жителя НКР',
        },
        # «Вы можете выбрать две черты из происхождения Выжившего, две черты жителя НКР
        # или одну черту и один перк» — эта подводка идёт в плашку, а не в «О происхождении»
        'traits_lead': True,
    },
}


# ---------------------------------------------------------------- утилиты
def fetch_body(art_id, alias, catid=27, sef=None):
    url = (SITE + sef) if sef else ('%s/index.php?option=com_content&view=article&id=%d:%s&catid=%d' % (SITE, art_id, alias, catid))
    out = subprocess.run(['curl', '-sS', '-L', '--max-time', '30', url], capture_output=True, text=True)
    s = out.stdout
    i = s.find('<div class="com-content-article__body">')
    if i < 0:
        raise SystemExit('не нашёл тело статьи: %s' % url)
    j = s.find('<div class="com-content-article__pagination', i)
    if j < 0:
        j = s.find('Предыдущий:', i)
    return s[i:j if j > i else len(s)]


CD_PLACEHOLDER = '{/CD}'
BR = '\u0001'          # метка переноса строки: переживает get_text(strip=True)


def _clean_text(t):
    """Убрать лишние пробелы: «мачете , бита» → «мачете, бита», «патронов .38» не трогаем."""
    t = re.sub(r'\s+([,.;:!?])(?=\s|$)', r'\1', t)   # точка в «.38 калибра» — не пунктуация
    t = re.sub(r',(?=[А-Яа-яЁёA-Za-z{«“])', ', ', t)    # «нож},{ключ» — вернуть пробел после запятой
    t = re.sub(r'\s+([»”])', r'\1', t)
    t = re.sub(r'([«“])\s+', r'\1', t)
    t = re.sub(r'\s+\}', '}', t)
    t = re.sub(r'\{ ', '{', t)
    return re.sub(r'[ \t]{2,}', ' ', t).strip()


def _text_of(el, mark_links=False):
    """Текст элемента с человеческими правилами:
       <br> → перевод строки; картинка Боевого Кубика → {/CD};
       при mark_links=True названия-ссылки на каталог оборачиваются в {} (это токены)."""
    el = copy.copy(el)
    for img in el.find_all('img'):
        alt = (img.get('alt') or '').lower()
        src = (img.get('src') or '').lower()
        if 'cd.png' in src or 'кубик' in alt or 'боевой кубик' in alt:
            img.replace_with(CD_PLACEHOLDER)
        else:
            img.decompose()
    for a in el.find_all('a'):
        href = a.get('href') or ''
        if mark_links and href.startswith('/'):
            a.replace_with('{%s}' % a.get_text(' ', strip=True))
        else:
            a.unwrap()
    for br in el.find_all('br'):
        br.replace_with(BR)                  # get_text(strip=True) съел бы обычный \n
    txt = _clean_text(el.get_text('', strip=False)).replace(BR, '\n')
    return '\n'.join(x.strip() for x in txt.split('\n')).strip()


def _split_para(t):
    """Строки, разлепленные <br>, — снова отдельные абзацы/пункты."""
    return [x.strip() for x in t.split('\n') if x.strip()]


def parse_body(raw):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(raw, 'lxml')
    intro, sections, cur = [], [], None
    intro_sec = {}                       # сюда падают таблицы, встреченные до первого h2/h3
    in_panel = lambda el: el.find_parent('div', class_='sppb-panel-group') is not None

    for el in soup.find_all(['h2', 'h3', 'p', 'ul', 'ol', 'div', 'table']):
        if el.name == 'table':
            # таблицы (места поражения, оснащение манипуляторов, добыча и т.п.)
            # раньше молча терялись: parse_body их не знал
            rows = []
            for tr in el.find_all('tr'):
                cells = []
                for c in tr.find_all(['td', 'th']):
                    cells.append({
                        'text': ' '.join(_split_para(_text_of(c, mark_links=True))),
                        'th': c.name == 'th',
                    })
                if cells:
                    rows.append(cells)
            if rows:
                head_up = [c['text'].upper() for c in rows[0]]
                if (len(rows[0]) == 3 and any('ОСОБЕН' in h for h in head_up)
                        and any('ПРЕИМУЩ' in h for h in head_up)
                        and any('НЕДОСТАТ' in h for h in head_up)):
                    # старая вёрстка черт таблицей: ОСОБЕННОСТЬ | ПРЕИМУЩЕСТВО | НЕДОСТАТОК.
                    # Черта должна быть с именем и жить в плашке — превращаем строки в черты.
                    items = [{'title': r[0]['text'], 'adv': r[1]['text'], 'draw': r[2]['text'],
                              'paras': [], 'list': []} for r in rows[1:]]
                    sections.append({'kind': 'group', 'items': items})
                    continue
                target = intro_sec if cur is None else cur
                target.setdefault('tables', []).append(rows)
                # маркер: таблица должна стоять в тексте там же, где в источнике
                target.setdefault('paras', []).append({'table': len(target['tables']) - 1})
            continue
        if el.name == 'div' and 'sppb-panel-group' not in (el.get('class') or []):
            continue          # прочие div — только обёртки SPPB, их текст берём из p/ul/h
        if el.name == 'div' and 'sppb-panel-group' in (el.get('class') or []):
            items = []
            for panel in el.find_all('div', class_='sppb-panel', recursive=False):
                ttl = panel.find('span', class_='sppb-panel-title')
                body = panel.find('div', class_='sppb-panel-body')
                if not ttl or not body:
                    continue
                adv = draw = ''
                paras = []
                for p in body.find_all('p'):
                    t = _text_of(p)
                    if not t:
                        continue
                    if re.match(r'(?i)^ПРИЕМУЩЕСТВО', t):
                        adv = re.sub(r'(?i)^ПРИЕМУЩЕСТВО:?\s*', '', t)
                    elif re.match(r'(?i)^НЕДОСТАТОК', t):
                        draw = re.sub(r'(?i)^НЕДОСТАТОК:?\s*', '', t)
                    else:
                        paras.append(t)
                items.append({
                    'title': _clean_text(ttl.get_text(' ', strip=True)),
                    'adv': adv, 'draw': draw, 'paras': paras,
                    'list': [x for li in body.find_all('li') for x in _split_para(_text_of(li, mark_links=True))],
                })
            if sections and sections[-1]['kind'] == 'group':
                sections[-1]['items'].extend(items)
            else:
                sections.append({'kind': 'group', 'items': items})
            continue
        if in_panel(el):
            continue
        if el.name in ('h2', 'h3'):
            cur = {'kind': 'text', 'title': _clean_text(el.get_text(' ', strip=True)), 'paras': [], 'list': []}
            sections.append(cur)
            continue
        if el.name == 'p':
            txt_p = re.sub(r'\s+', ' ', el.get_text(' ', strip=True))
            kids = [k for k in el.children if getattr(k, 'name', None) is not None]
            # старая вёрстка (до SPPB) размечена жирным вместо заголовков: <p><strong>НАЕМНИК</strong></p>
            if (len(kids) == 1 and kids[0].name in ('strong', 'b') and txt_p
                    and len(txt_p) <= 80 and kids[0].get_text(' ', strip=True).strip() == txt_p):
                cur = {'kind': 'text', 'title': txt_p.strip(), 'paras': [], 'list': []}
                sections.append(cur)
                continue
            # несколько абзацев, склеенных через <br /> — разлепляем обратно
            if el.find('br'):
                parts, buf = [], []
                for node in el.children:
                    if getattr(node, 'name', None) == 'br':
                        parts.append(buf); buf = []
                    else:
                        buf.append(node.get_text(' ', strip=True) if getattr(node, 'name', None) else str(node))
                parts.append(buf)
                for part in parts:
                    t = re.sub(r'\s+', ' ', ' '.join(part)).strip()
                    if t:
                        (intro if cur is None else cur['paras']).append(t)
                continue
        if el.name in ('ul', 'ol'):
            if cur is not None:
                for li in el.find_all('li', recursive=False):
                    cur['list'].extend(_split_para(_text_of(li, mark_links=True)))
            continue
        for t in _split_para(_text_of(el)):
            (intro if cur is None else cur['paras']).append(t)
    def _glue(paras):
        out = []
        for p in paras:
            if isinstance(p, dict):          # маркер таблицы
                out.append(p); continue
            if out and isinstance(out[-1], str) and not re.search(r'[.!?:»”)]$', out[-1]):
                out[-1] = out[-1] + ' ' + p
            else:
                out.append(p)
        return out

    intro = _glue(intro)
    for sec in sections:
        if sec.get('kind') == 'text':
            sec['paras'] = _glue(sec['paras'])
    return {'intro': intro, 'sections': sections, 'intro_tables': intro_sec.get('tables', [])}


def wrap_item(text, terms):
    """Оборачивает термины в {} (длинные первыми), не задевая уже обёрнутое и {/CD}."""
    out = text
    for t in sorted(terms, key=len, reverse=True):
        out = re.sub(r'(?<![\w{])' + re.escape(t) + r'(?![\w}])', '{' + t + '}', out, flags=re.I)
    return out


def patched(spec, text):
    """Возврат утраченных при переносе фрагментов (spec['text_patches'])."""
    for needle, repl in spec.get('text_patches', []):
        if needle in text:
            text = text.replace(needle, repl)
    return text


def esc(x):
    # quote=False: кавычки внутри токенов {} должны остаться как есть,
    # иначе ReReplacer будет искать &quot; вместо "
    return html.escape(x, quote=False)


def data_uri_file(url_path, max_w, quality=72):
    IMG_CACHE.mkdir(parents=True, exist_ok=True)
    local = IMG_CACHE / os.path.basename(url_path)
    if not local.exists():
        subprocess.run(['curl', '-sS', '-L', '--max-time', '60', '-o', str(local), SITE + '/' + url_path], check=True)
    from PIL import Image
    im = Image.open(local)
    if im.width > max_w:
        im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'WEBP', quality=quality, method=5)
    return 'data:image/webp;base64,' + base64.b64encode(buf.getvalue()).decode()



def render_tables(tables, spec, sec_title=''):
    """Таблицы каталога: тот же класс, что в каталоге (.acard-table) + .bt-able
    (на узком экране JS транспонирует таблицу в карточки)."""
    out = []
    terms = spec.get('table_wrap', {}).get(sec_title, {})
    for t_idx, rows in enumerate(tables):
        head, body = None, rows
        if rows and all(c['th'] for c in rows[0]):
            head, body = rows[0], rows[1:]
        # 2 столбца на телефоне читаются нормально — транспонировать не нужно,
        # .bt-able (свёртка в «поле | значение») включаем только для широких таблиц
        wide = max(len(r) for r in rows) > 2
        out.append('<div class="table-wrap">')
        out.append('<table class="acard-table%s orig-table">' % (' bt-able' if wide else ''))
        if head:
            out.append('  <thead><tr>%s</tr></thead>'
                       % ''.join('<th>%s</th>' % esc(c['text']) for c in head))
        out.append('  <tbody>')
        for r_idx, row in enumerate(body):
            cells = []
            for c_idx, c in enumerate(row):
                text = c['text']
                wrapped = terms.get((t_idx, r_idx, c_idx), [])
                if wrapped:
                    text = wrap_item(text, wrapped)
                tag = 'th' if c['th'] else 'td'
                # data-th — подпись колонки: на мобильном CSS транспонирует строку
                # в пары «поле | значение» через td::before{content:attr(data-th)}
                label = esc(head[c_idx]['text']) if head and c_idx < len(head) else ''
                cells.append('<%s data-th="%s">%s</%s>' % (tag, label, esc(text), tag))
            out.append('    <tr>%s</tr>' % ''.join(cells))
        out.append('  </tbody>')
        out.append('</table>')
        out.append('</div>')
    return out


# ---------------------------------------------------------------- рендер фрагмента
def render_fragment(spec, D):
    """Фрагмент статьи в наших классах — то, что вставляется в Joomla."""
    out = []
    intro = list(spec.get('intro_prepend', [])) + D['intro']
    sections = list(D['sections'])

    out.append('<h1 class="page-title">%s</h1>' % esc(spec['title']))
    out.append('')
    out.append('<div class="row orig-hero">')
    if intro:
        out.append('  <div class="col-md-6"><p class="descr orig-lead">%s</p></div>' % esc(patched(spec, intro[0])))
    out.append('</div>')

    traits_lead = ''
    if spec.get('traits_lead') and len(intro) > 1 and re.search(r'(?i)черт', intro[-1]):
        traits_lead = intro.pop()

    if len(intro) > 1:
        out.append('')
        out.append('<div class="sec-block"><h3 class="sec">%s</h3><div class="sec-line"></div></div>' % esc(spec['about_title']))
        for p in intro[1:]:
            out.append('<p class="descr">%s</p>' % esc(patched(spec, p)))
        out.append('')

    def is_trait_title(t):
        return t.strip().lower().startswith('черт')

    def is_trait_group(g):
        return g['kind'] == 'group' and any(i['adv'] or i['draw'] for i in g['items'])

    i = 0
    while i < len(sections):
        sec = sections[i]

        # ---- ЧЕРТЫ: кремовая плашка с оранжевой тенью (.note-block) — всегда для черт
        if sec['kind'] == 'text' and is_trait_title(sec['title']):
            nxt = sections[i + 1] if i + 1 < len(sections) else None
            out.append('<div class="note-block">')
            out.append('  <h3 class="note-title">%s</h3>'
                       % esc(spec.get('trait_titles', {}).get(sec['title'], sec['title'])))
            for p in spec.get('traits_prepend', []):
                out.append('  <p class="descr">%s</p>' % esc(p))
            for p in sec['paras']:
                out.append('  <p class="descr">%s</p>' % esc(patched(spec, p)))
            if traits_lead:
                out.append('  <p class="descr">%s</p>' % esc(traits_lead))
                traits_lead = ''
            if sec['list']:
                out.append('  <ul class="orig-list">')
                for li in sec['list']:
                    out.append('    <li>%s</li>' % esc(patched(spec, li)))
                out.append('  </ul>')
            if nxt is not None and is_trait_group(nxt):
                out.append('  <div class="atabs-block"%s>' % (' style="margin-top:16px"' if (sec['paras'] or sec['list']) else ''))
                for it in nxt['items']:
                    out.append('    <div class="asp">')
                    out.append('      <button class="asp-h" type="button">%s<span class="asp-caret">&#9656;</span></button>' % esc(it['title']))
                    out.append('      <div class="asp-b"><div class="asp-bi">')
                    if it['adv']:
                        out.append('        <p class="descr"><b>ПРИЕМУЩЕСТВО:</b> %s</p>' % esc(it['adv']))
                    if it['draw']:
                        out.append('        <p class="descr"%s><b>НЕДОСТАТОК:</b> %s</p>'
                                   % (' style="margin-top:10px"' if it['adv'] else '', esc(it['draw'])))
                    for p in it['paras']:
                        out.append('        <p class="descr">%s</p>' % esc(patched(spec, p)))
                    out.append('      </div></div>')
                    out.append('    </div>')
                out.append('  </div>')
                i += 1
            out.append('</div>')
            out.append('')
            i += 1
            continue

        # ---- группа черт без своего заголовка — тоже в плашку
        if is_trait_group(sec):
            out.append('<div class="note-block">')
            out.append('  <h3 class="note-title">Черты</h3>')
            out.append('  <div class="atabs-block">')
            for it in sec['items']:
                out.append('    <div class="asp">')
                out.append('      <button class="asp-h" type="button">%s<span class="asp-caret">&#9656;</span></button>' % esc(it['title']))
                out.append('      <div class="asp-b"><div class="asp-bi">')
                if it['adv']:
                    out.append('        <p class="descr"><b>ПРИЕМУЩЕСТВО:</b> %s</p>' % esc(it['adv']))
                if it['draw']:
                    out.append('        <p class="descr"%s><b>НЕДОСТАТОК:</b> %s</p>'
                               % (' style="margin-top:10px"' if it['adv'] else '', esc(it['draw'])))
                for p in it['paras']:
                    out.append('        <p class="descr">%s</p>' % esc(patched(spec, p)))
                out.append('      </div></div>')
                out.append('    </div>')
            out.append('  </div>')
            out.append('</div>')
            out.append('')
            i += 1
            continue

        # ---- пустой заголовок перед группой — пропускаем (он у самой группы)
        nxt = sections[i + 1] if i + 1 < len(sections) else None
        if sec['kind'] == 'text' and not sec['paras'] and not sec['list'] and nxt is not None and nxt['kind'] == 'group':
            i += 1
            continue

        # ---- единственный комплект: каноническое оформление (спойлер .asp),
        #      но на всю ширину — иначе половина ряда пустует
        single = spec.get('single_kit')
        if sec['kind'] == 'text' and single and sec['title'] == single['section']:
            lw = spec.get('list_wrap', {}).get(sec['title'], {})
            out.append('<div class="sec-block"><h3 class="sec">%s</h3><div class="sec-line"></div></div>'
                       % esc(single.get('heading', sec['title'])))
            out.append('<div class="row load-row">')
            out.append('  <div class="col-12">')
            out.append('    <div class="asp">')
            out.append('      <button class="asp-h" type="button">%s<span class="asp-caret">&#9656;</span></button>'
                       % esc(single['title']))
            out.append('      <div class="asp-b"><div class="asp-bi">')
            for p_ in sec['paras']:
                out.append('        <p class="descr">%s</p>' % esc(patched(spec, p_)))
            if sec['list']:
                out.append('        <ul class="load-list">')
                for li_idx, li in enumerate(sec['list']):
                    line = patched(spec, li)
                    terms = lw.get(li_idx, [])
                    if terms:
                        line = wrap_item(line, terms)
                    out.append('          <li>%s</li>' % esc(line))
                out.append('        </ul>')
            out.append('      </div></div>')
            out.append('    </div>')
            out.append('  </div>')
            out.append('</div>')
            out.append('')
            i += 1
            continue

        # ---- обычный текст
        if sec['kind'] == 'text':
            out.append('<div class="sec-block"><h3 class="sec">%s</h3><div class="sec-line"></div></div>' % esc(sec['title']))
            for p in sec['paras']:
                if isinstance(p, dict) and 'table' in p:
                    out.extend(render_tables([sec['tables'][p['table']]], spec, sec['title']))
                    continue
                out.append('<p class="descr">%s</p>' % esc(patched(spec, p)))
            if sec['list']:
                out.append('<ul class="orig-list">')
                lw = spec.get('list_wrap', {}).get(sec['title'], {})
                for li_idx, li in enumerate(sec['list']):
                    line = patched(spec, li)
                    terms = lw.get(li_idx, [])
                    if terms:
                        line = wrap_item(line, terms)
                    if spec.get('bold_list_lead'):
                        m = re.match(r'^([^:]{2,40}):\s*(.+)$', li, re.S)
                        if m:
                            line = '<b>%s:</b> %s' % (esc(m.group(1)), esc(m.group(2)))
                            out.append('  <li>%s</li>' % line)
                            continue
                    out.append('  <li>%s</li>' % esc(line))
                out.append('</ul>')
            out.append('')
            i += 1
            continue

        # ---- комплекты снаряжения: спойлеры в 2 колонки
        out.append('<div class="sec-block"><h3 class="sec">Выберите комплект снаряжения</h3><div class="sec-line"></div></div>')
        out.append('<div class="row load-row">')
        for li_idx, it in enumerate(sec['items']):
            out.append('  <div class="col-md-6">')
            out.append('    <div class="asp">')
            out.append('      <button class="asp-h" type="button">%s<span class="asp-caret">&#9656;</span></button>' % esc(it['title']))
            out.append('      <div class="asp-b"><div class="asp-bi">')
            for p in it['paras']:
                out.append('        <p class="descr">%s</p>' % esc(patched(spec, p)))
            if it['list']:
                out.append('        <ul class="load-list">')
                for i_idx, li in enumerate(it['list']):
                    # висячие пробелы ВНУТРИ кавычек: «" Случайная еда "» -> «"Случайная еда"»
                    li = patched(spec, li)     # опечатки источника правятся и в списках
                    li = re.sub(r'"\s+([^"]*?)\s+"', r'"\1"', li)
                    terms = spec.get('wrap', {}).get((li_idx, i_idx), [])
                    line = wrap_item(li, terms) if terms else li
                    out.append('          <li>%s</li>' % esc(line))
                out.append('        </ul>')
            out.append('      </div></div>')
            out.append('    </div>')
            out.append('  </div>')
        out.append('</div>')
        out.append('')
        i += 1
    return '\n'.join(out)


def render_preview(spec, D, fragment):
    cat_css = (ROOT / 'assets' / 'catalog.css').read_text(encoding='utf-8')
    cat_js = (ROOT / 'assets' / 'catalog.js').read_text(encoding='utf-8')
    bg = data_uri_file('images/main-background.jpg', 1400, 70)
    portrait = data_uri_file(spec['portrait'], 700, 80)

    # в превью дописываем портрет в шапку
    frag = fragment.replace('<div class="row orig-hero">',
                            '<div class="row orig-hero">\n  <div class="col-md-6 hero-img"><img src="%s" alt="%s"></div>'
                            % (portrait, esc(spec['origin'])), 1)

    extra = (ROOT / 'assets' / 'origins-article.css').read_text(encoding='utf-8')
    extra = 'body{background-image:url("%s");background-size:cover;background-attachment:fixed;background-position:center}' % bg + extra


    return '''<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s — превью страницы происхождения</title>
<style>
%s
%s
</style></head>
<body>
<div class="catalog origins-article">
  <div class="container">
%s
  </div>
</div>
<script>%s</script>
</body></html>''' % (esc(spec['title']), cat_css, extra, frag, cat_js)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('article', help='ключ из ARTICLES (например: bos)')
    ap.add_argument('--body', help='сохранённое тело статьи (иначе скачать с сайта)')
    args = ap.parse_args()

    if args.article not in ARTICLES:
        raise SystemExit('нет спецификации: %s (есть: %s)' % (args.article, ', '.join(ARTICLES)))
    spec = ARTICLES[args.article]

    raw = Path(args.body).read_text(encoding='utf-8') if args.body else fetch_body(spec.get('id'), spec['alias'], sef=spec.get('sef'))
    D = parse_body(raw)

    # комплекты, размеченные на старом сайте жирными подзаголовками (SPPB-панелей там не было):
    # собираем их в один блок «Выберите комплект снаряжения»
    if spec.get('kit_sections'):
        names = {t.upper(): (disp, (rest_[0] if rest_ else None))
                 for t, disp, *rest_ in spec['kit_sections']}
        items, rest = [], []
        for sec in D['sections']:
            if sec.get('kind') == 'text' and sec['title'].upper() in names:
                disp, override = names[sec['title'].upper()]
                paras = [q for q in sec['paras']
                         if not re.match(r'(?i)^вы получаете следующее оборудование', q)]
                items.append({'title': disp, 'paras': paras,
                              'list': override or sec['list'], 'adv': '', 'draw': ''})
            else:
                rest.append(sec)
        D['sections'] = rest + ([{'kind': 'group', 'items': items}] if items else [])

    if spec.get('trait_renames'):
        for sec in D['sections']:
            if sec.get('kind') == 'group':
                for it in sec['items']:
                    it['title'] = spec['trait_renames'].get(it['title'], it['title'])

    # лид — только первое предложение вступления, остальное уходит в «О происхождении»
    if spec.get('lead_sentences') == 1 and D['intro']:
        m = re.match(r'^(.*?[.!?])\s+(.*)$', D['intro'][0], re.S)
        if m:
            D['intro'][0:1] = [m.group(1), m.group(2)]

    fragment = render_fragment(spec, D)
    preview = render_preview(spec, D, fragment)

    (ROOT / 'out' / 'origins').mkdir(parents=True, exist_ok=True)
    (ROOT / 'docs' / 'mockups').mkdir(parents=True, exist_ok=True)
    fpath = ROOT / 'out' / 'origins' / (spec['alias'] + '.html')
    ppath = ROOT / 'docs' / 'mockups' / (spec['alias'] + '.html')
    fpath.write_text(fragment, encoding='utf-8')
    ppath.write_text(preview, encoding='utf-8')

    toks = []
    for t in re.findall(r'\{[^{}\n]{2,70}\}', re.sub(r'<[^>]+>', '', fragment)):
        if t not in toks:
            toks.append(t)

    print('фрагмент : %s (%d КБ)' % (fpath.relative_to(ROOT), len(fragment) // 1024))
    print('превью   : %s (%d КБ)' % (ppath.relative_to(ROOT), len(preview) // 1024))
    print('секций: %d | спойлеров: %d | токенов: %d'
          % (len(D['sections']), sum(len(s['items']) for s in D['sections'] if s['kind'] == 'group'), len(toks)))
    print('токены:')
    for t in toks:
        print('   ' + t)


if __name__ == '__main__':
    main()
