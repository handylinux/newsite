# f2d20-joomla-pages — создатель страниц каталога для Joomla

Генерирует **статичные страницы каталога** (Fallout 2d20) из данных
companion-репозитория (`data/companion/equipment` + i18n `ru-RU`) в
утверждённой вёрстке и публикует их в Joomla **через Web Services API**.

Принципиальное:

- **Статья com_content = чистый HTML-фрагмент** (bootstrap-сетка, наши
  классы). **SP Page Builder НЕ используется — от него отказались.**
- **CSS и JS каталога — отдельные файлы** (`assets/catalog.css`,
  `assets/catalog.js`), встраиваются в шаблон сайта / переназначения.
  В статьи они не попадают.
- **Публикация через API, не через SQL**: материал ищется по
  alias+категории; есть — обновляется, нет — создаётся (идемпотентно).
- **Терминология: у брони ПРОЧНОСТЬ** (поле `hp` companion). Слова
  «здоровье»/«ОЗ» в выводе не используются — исходные тексты с «ОЗ»
  заменяются при рендере (`data.term_fix`).
- Данные 1:1 с источником: секции/таблицы рисуются только то, что есть
  в данных; русские тексты книги/старого сайта кладутся в `overrides/`.

## Источники данных

- **Companion (основной, данные + переводы)**: `rpg-companios/Fallout-2d20-companion`
  — `modules/fallout/data/…` + `modules/fallout/i18n/ru-RU/data/…`. Есть всё:
  оружие/моды/броня/СБ, **качества и эффекты оружия (RU)**, consumables
  (еда 78 / напитки 22 / препараты 33 / журналы 95), одежда, общий товар.
  Понимает оба расклада (новый `modules/fallout` и старый `data/companion`).
- `datacache/` — мини-копия переводов (качества/эффекты/consumables/одежда)
  на случай недоступности клона; /tmp не переживает перезапуск сессии.
- **helper (только PA-моды)**: `handylinux/Fallout-2d20-helper` — fr-тексты
  модов; русские тексты PA-модов берём из книги/старого сайта (overrides).

```bash
git clone https://github.com/rpg-companios/Fallout-2d20-companion.git ../Fallout-2d20-companion
```

## Структура

```
assets/
  catalog.css          стили каталога (сетка, карточки, табы, аккордеоны,
                       мод-таблицы, плашки, мобильная транспонировка)
  catalog.js           табы (fade 150ms, области .atabs-block), аккордеоны
                       (slide 400ms, макс 1 открыт), bt-таблицы (<768px)
docs/
  standard.md          стандарт каталога: раскладка, терминология, токены
  token-index.md       токены {…} → ссылки: инструмент, правила, деплой
make_pages/
  html.py              строительные блоки вёрстки (карточки, табы,
                       аккордеоны, плашки, сборка статьи)
  data.py              загрузка companion + overrides, slugify, term_fix
  armor.py             обычная броня (карточки, варианты, мод-секции)
  power_armor.py       силовая броня (система / обшивка / Mk, каркас)
  joomla_api.py        REST-клиент com_content (find/create/update)
  cli.py               build / push
plugins-src/f2d20/     плагин токенов: f2d20.php, terms.json (подсказки),
                       catalog-keys.json (словарь ссылок, собирается)
overrides/             данные сверх companion (наши русские таблицы)
  catalog-index.json   РУЧНОЕ для индекса токенов: разделы, синонимы,
                       исключения, приоритеты, игнор-токены
  pa_system_mods_ru.json   21 системный мод (старый сайт = книга)
  x01.json                 X-01: описание, плашки, 6 обшивок, 20 Mk
  leatherArmor.json        кожаная: карточки/варианты/17 модов (v9)
datacache/             переводы системных словарей (страховка):
                       качества/эффекты RU, consumables-ru, одежда, имена оружия
out/                   собранные страницы (build), в git не входит
config.example.json    образец конфига (скопировать в config.json)
```

## Быстрый старт

Python 3.8+, зависимостей нет (только стандартная библиотека).

```bash
# 1. companion-репозиторий рядом (или указать repo_dir в config.json)
git clone https://github.com/rpg-companios/Fallout-2d20-companion.git ../Fallout-2d20-companion

# 2. конфиг
cp config.example.json config.json   # поправить repo_dir, категории

# 3. сборка в статичные файлы (смотрим глазами перед отправкой)
python -m make_pages build --set x01 --set leatherArmor
python -m make_pages build --all-power --all-armor   # вся броня
python -m make_pages build --weapons                 # всё оружие (140 страниц)
# -> out/<alias>.html, out/weapons/<alias>.html

# 4. публикация через Joomla API
JOOMLA_SITE=https://ваш-сайт JOOMLA_TOKEN=<API-токен> \
    python -m make_pages push --set x01
JOOMLA_SITE=… JOOMLA_TOKEN=… python -m make_pages push --weapons
#   --dry  — собрать и показать план, ничего не отправляя
```

## Оружие (конвейер)

```bash
# 1. (разово, при обновлении дампа) извлечение из дампа старого сайта:
python3 tools/extract_weapons_dump.py /путь/c54016_fallout_2d20_ru.sql
#   -> overrides/weapons-dump.json (143 статьи, 140 оружий, 744 мод-спойлера;
#      лендинги категорий отсеиваются; токены {/CD}/{Термин} 1:1, дубли
#      тултипов вырезаны словарём datacache/rereplacer-70.sql)

# 2. сборка: python -m make_pages build --weapons
#    -> out/weapons/*.html + weapons-push.json (манифест)
#       + weapons-mismatch.json (сверка цифр с companion)
#       + weapons-missing-terms.json (термины вне ReReplacer)
#       + weapons-images.json (карта старая->новая картинка)

# 3. sql/73_weapons_categories.sql — выполнить в базе (алиасы категорий
#    как на старом сайте: snaryazhenie -> strelkovoe-oruzhie, vzryvchatka, ...)

# 4. картинки: old images/* -> images/weapons/<alias>.<ext> (карта в
#    weapons-images.json); отсутствующие — с fandom по названию.

# 5. публикация: python -m make_pages push --weapons
#    (категории ищутся по alias, статьи — idempotent по alias+catid;
#     ЗАТИРАЮТ содержимое существующих материалов — решено пользователем)
```

Терминология: push оружия идёт ПОСЛЕ активации правил ReReplacer (sql/70):
в текстах страниц токены `{/CD}` (боевой кубик) и `{Термин}` (тултип).
Новые термины, которых нет в sql/70, — `out/weapons/weapons-missing-terms.json`.

## Напитки

```bash
python3 tools/build_drinks.py --refresh   # данные из companion → overrides/drinks.json
python3 tools/build_drinks.py             # страницы: out/drinks/ + превью
python3 tools/build_drinks.py --push      # черновики на сайт (JOOMLA_TOKEN)
python3 tools/build_drinks.py --push --publish
```

Вёрстка 7+4: слева заголовок и картинка (место пока зарезервировано),
справа вертикальная таблица из 7 строк, ниже — строка под текст.
Тест: `python3 tools/test_drinks.py`. Подробно — `docs/standard.md` §1.1.

Смотреть локально (без Joomla):

```bash
python3 tools/preview_server.py       # http://localhost:8123/ — список превью
```

Сетку статьи даёт `assets/catalog.css`; bootstrap для превью ставится один раз
(`npm pack bootstrap@5.3.3`, файл → `out/vendor/bootstrap.min.css`) и без него
страницы всё равно открываются.

Скриншоты (посмотреть вёрстку, когда браузера нет):

```bash
npm i --no-save puppeteer-core @sparticuz/chromium
node tools/shot_pages.js                       # out/shots/desk-*.png, mob-*.png
node tools/shot_pages.js --only nyuka-kola --width 1440
```

## Превью: поднять с нуля

`out/`, `images/` и `node_modules` песочница не сохраняет — после перезапуска
одна команда собирает всё заново (bootstrap в `out/vendor`, картинки из
`art-local`, страницы напитков, готовый арт) и поднимает сервер:

```bash
tools/preview_up.sh              # собрать и открыть на 0.0.0.0:8123
tools/preview_up.sh --no-serve   # только собрать
```

## Арт предметов: поиск → выбор → своя генерация

```bash
# 1. кандидаты по названию (например ArtStation: site:artstation.com «Нюка-Кола» Fallout)
#    файлы → out/art/<alias>/, рядом sources.json {файл: {author, url, title}}
python3 tools/art_picker.py            # галерея: out/art/index.html (Live preview: /)
```

2. Владелец смотрит галерею и называет номер.
3. Выбранный файл идёт **референсом** в генерацию своего варианта (стиль/композиция,
   не копия): `generate_image` с `images=[референс]`.
4. Обработка: `python3 tools/art_finalize.py <файл> --alias nyuka-kola --transparent --webp`
   — обрезает поле по самому предмету (царапины на бумаге рамку не тянут),
   вырезает бумагу в прозрачность, уменьшает до 1200 px и кладёт в
   `images/<раздел>/<alias>.webp` (`images/` вне git: файл живёт на сайте).
5. Прописать `image` в `overrides/<раздел>.json`, пересобрать страницы
   (`build_drinks.py`), затем залить файл на сайт в тот же путь и выложить статьи.
   С `--local` рядом кладётся `art-local/<alias>.webp` — это исходник в git,
   из него `import_art_images.py` раскладывает версии на сайт.

Права: чужой арт — только референс, на сайт идёт своя генерация. Официальные
изображения игры (Fallout Wiki, CC BY-SA) допустимы с указанием источника —
для вики предметов они предпочтительнее фан-арта.

## Токены `{…}` → ссылки на каталог

Автор пишет `{Боевой нож}`, `{10-мм пистолета}` — плагин подставляет ссылку,
падеж сохраняется. `{/CD}` — кубик, `{Тихое}`/«Тихое» — подсказка качества.
Статьи не меняются: правится словарь, а не текст.

```bash
python3 tools/build_catalog_index.py                 # индекс + словарь плагина + отчёты
python3 tools/build_catalog_index.py --search "трость"
python3 tools/build_catalog_index.py --check         # что не распозналось
python3 tools/build_token_studio.py                  # out/token-studio.html (офлайн)
python3 tools/build_catalog_index.py --from-site     # адреса из базы сайта
python3 tools/build_catalog_index.py --verify        # проверка ссылок по HTTP
./tools/deploy_plugin.sh                             # плагин + словарь на сайт
```

- Словарь: `plugins-src/f2d20/catalog-keys.json` (в git), правится через
  `overrides/catalog-index.json` (разделы, синонимы, `prefer`, `exclude_forms`).
- Раздел без страниц (`published: false`) — токен узнаётся, но ссылкой не становится:
  отчёт `docs/catalog-index.md` служит планом наполнения.
- Морфология (`pymorphy3`) нужна только при сборке, на сервере её нет.
- Подробно: `docs/token-index.md`; тесты: `tools/test_catalog_index.py`,
  `node tools/test_token_studio.js`, `php tools/test_f2d20.php`
  (без PHP — `node tools/run_php_test.js`).

## CSS и JS для сайта (подключить один раз)

В статье НЕТ ни `<style>`, ни `<script>` — вся стилизация в двух файлах,
они встраиваются в шаблон (например, Helix: custom CSS/JS, или любым
способом «переназначения»). Подключать на ВСЕХ страницах каталога
(или в шаблоне глобально — классы уникальны, конфликтов нет):

- `assets/catalog.css` — стили каталога. Скоуплен под `.catalog`
  (обёртка есть в каждой статье), bootstrap-сетка самодостаточна:
  при наличии на сайте bootstrap v5 его сетка не конфликтует —
  правила каталога специфичнее.
- `assets/catalog.js` — поведение: табы (fade 150ms), аккордеоны
  (slide 400ms, максимум 1 открыт в панели), мобильная транспонировка
  мод-таблиц (<768px). Не зависит от jQuery. Вешается автоматически по
  классам — инициализации не требует. Подключать в шаблоне (defer).

Требование к контент-фильтрам Joomla: группа, под которой публикуются
материалы, не должна вырезать `div/table/button/data-*` (у super admin
фильтрации нет по умолчанию).

## Настройка Joomla (один раз)

1. Включить плагины **Web Services - Content** и **Joomla API Authentication**.
2. У пользователя (Магазин пользователей → профиль → вкладка
   **API Tokens**) создать токен. Это значение — в `JOOMLA_TOKEN`.
3. Токен передаётся заголовком `X-Joomla-Token`.
4. Проверить, что фильтры контента для группы пользователя не вырезают
   `div/table` (для super admin по умолчанию фильтрации нет).

Скрипт сам находит материал по alias в категории, создаёт или обновляет.
Картинки (`images/armor/<alias>.png`) заливаются в Media вручную —
API-клиент их не трогает.

## Формат overrides

`overrides/<set>.json` — дополнение к companion-данным (необязательно,
сборка работает и без него):

- `descr` — текст описания;
- `notes` — плашки: `[[заголовок, текст], ...]`; плейсхолдеры
  `{FRAME_STR}/{FRAME_W}/{FRAME_COST}/{FRAME_RARITY}` подставляются из
  каркаса companion;
- `cards` / `variants` — карточки частей и вариантные таблицы
  (если утверждённые данные отличаются от companion);
- `mod_sections` — секции модов обычной брони:
  `[["Заголовок", {"tab_titles": [...], "tabs": [[спойлеры...], ...]}]]`,
  спойлер: `{"title", "heads", "rows"}` (ячейки `{"tag","text","colspan"}`);
- для силовой брони: `system_mods_file` (файл системных модов,
  14 ячеек: шапка+данные) или `system`, `coats` (обшивки),
  `mk` + `mk_heads` (улучшения Mk II–VI).

Токены ReReplacer (`{/CD}` — иконка боевого кубика, `{Термин}` — тултип)
остаются в тексте **как есть** — их подставляет ReReplacer на сайте
(правила sql/70). Генератор их не рендерит и не удаляет.

## Состояние

| Сет | Страница | Данные |
|---|---|---|
| X-01 | полная (3 секции модов, 47 модов, 2 плашки) | companion + книга (overrides) |
| Кожаная | полная (17 модов, варианты) | overrides (v9) |
| Остальные силовые/обычные | каркас + карточки + варианты | companion (моды — следующими overrides) |
| Еда | 78 записей RU в companion (старый сайт: 77) | consumables/food + food-ru |
| Напитки | 22 записи RU («Нюка-Кола», …) | consumables/drinks + drinks-ru |
| Препараты | 33 записи RU («Стимулятор», «Аддиктол», …) | consumables/chems + chems-ru |
| Журналы | 95 записей RU | consumables/magazines |
| Одежда | 3 записи (в companion мало — одежда из книги) | equipment/clothes |
| **Оружие** | **140 страниц собрано 1:1 со старого сайта** (744 мод-таблицы; Гладкоствол = эталон v3) | дамп (overrides/weapons-dump.json) + companion для сверки |
| Качества/эффекты оружия | 42 RU-имени («Вплотную», «Порочный», «Ненадежное»…) | system/qualities + damageEffects |

Инструмент токенов готов: 642 предмета, 6370 словоформ, 253 со ссылкой
(оружие 140, броня 7, силовая 6, еда 64, бестиарий 21, происхождения 14);
389 «ждут страницы» — это и есть план по напиткам, препаратам, одежде, журналам.
Цифры обновляются: `python3 tools/build_catalog_index.py --stats`.

Известное расхождение источников: в helper-репо (Fallout-2d20-helper)
вес улучшений Mk и обшивок вдвое меньше книжного — источник истины
по X-01 **книга** (вес берётся из неё).

## Дизайн (что утверждено и не меняется)

- раскладка и поведение — эталоны: «Кожаная броня v9», «Гладкоствол v3»,
  «X-01» (3 секции модов);
- табы: active/hover `#F2C74B`, текст чёрный, radius 6px, без underline;
  смена панели — fade opacity 150ms linear, без transform;
- аккордеон: slide 400ms swing («шторка» — анимируется высота), caret 0.4s,
  максимум 1 открытый в панели; grid-rows/translateY не использовать;
- мод-таблицы: все строки `#F8F1DA` под чёрной шапкой (без зебры);
- на мобильном мод-таблицы транспонируются, вариантные — нет;
- части называются единообразно: ШЛЕМ / ТЕЛО / РУКИ / НОГИ;
- «Назад в категорию» — от Joomla, в шаблон статьи не входит.

## Шаблон: альтернативный макет «Каталог» (заголовки, кнопка категории)

Два файла из `templates-override/helix/com_content/article/` кладутся в шаблон:

```
templates/shaper_helixultimate/html/com_content/article/catalog.php
templates/shaper_helixultimate/html/com_content/article/catalog.xml
```

Штатный `default.php` НЕ трогается: `catalog.php` запускает его и правит
готовый вывод (обновление Helix безопасно).

После установки у каждого материала появляется (вкладка «Опции»):
- «Альтернативный макет» → «Каталог»;
- «Наш заголовок (в контенте)» — вкл: Joomla-заголовок скрыт, наш .page-title
  виден; выкл: контентный заголовок вырезан, виден Joomla-заголовок
  (полное скрытие из HTML, не display:none);
- «Кнопка „Назад в категорию“» — кнопка в стиле «Вперед/Назад»
  (btn btn-sm btn-secondary + icon-chevron-left) над заголовком.

Материалы БЕЗ макета «Каталог» рендерятся как раньше — гибкость per-article.
