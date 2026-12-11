# Картинки для карточек витрин (fandom)

Пайплайн: `tools/fetch_cards.py` — берёт список материалов из `out/<раздел>/manifest.json`,
ищет иконку предмета на `fallout.fandom.com`, скачивает, приводит к квадрату 240×240
с прозрачным фоном и сохраняет webp в `art-cache/cards/<alias>.webp`.

## Как ищет

1. **Прямая проверка имени файла** (основной путь): `File:FO76 <Название>.png`,
   `File:FO4 …`, `File:FO3 …`, `File:FNV …`, `File:Fallout4 …` и варианты написания
   (с дефисом, без дефиса, с пробелом, в нижнем регистре). Попадание почти всегда
   точное, потому что это канонические имена иконок на вики.
2. **Файлы страницы** предмета — если прямых совпадений нет: выбирается файл,
   в имени которого есть название предмета, с бонусами за квадратность и PNG и
   штрафами за `logo/map/screenshot/icon weight` и за `.jpg` (на этой вики jpg —
   почти всегда скриншот локации).
3. **Поиск по пространству «Файл»** — последний резерв.
4. **Разбавленные версии** (`*-diluted`) берут арт базового предмета.

## Ручные правки

`art-cache/cards-map.json` — карта `алиас → {file, page, source}`. Запись с
`"manual": true` имеет приоритет над подбором. Запись `{"skip": true}` исключает
материал (например, у хема «Фьюри» на вики нет иконки — только скриншоты).

## Отчёт

`art-cache/cards-report.csv`: алиас, предмет, английское название, страница,
файл, источник, счёт, статус. После каждого прогона дописывается.

## Запуск

```bash
python3 tools/fetch_cards.py --category drinks        # только напитки
python3 tools/fetch_cards.py --category chems --limit 5
python3 tools/fetch_cards.py --category all --dry     # подобрать, не качать
python3 tools/fetch_cards.py --category all --upload  # залить webp на сайт в images/cards/
```

Шаблон витрины (`blog_showcase.php`) ищет картинку в порядке:
`images/cards/<alias>.webp` → `images/<folder>/<alias>.png` → первое `<img>` из текста.

## Результат прогона (drinks + chems)

- 55 материалов: **41 иконка получена**, 14 — на вики нет иконки (только .jpg-скриншоты
  или вообще ничего): `refreshing-beverage`, `tarberry-juice`, `potato-juice`,
  `skeeto-spit`, `calmex`, `buffjet`, `jet-fuel`, `overdrive`, `psychobuff`,
  `psycho-jet`, `psychotats`, `ultra-jet`, `mentats-orange`, `mentats-grape`.
- `fury` исключён вручную: единственный файл с названием — «Fury grenade recipe»,
  это записка, а не хем.
- Требуется `F2D20_REPO=/tmp/f2c` (клон companion) или `repo_dir` в `config.json`
  для английских названий.

## Про лицензии

Иконки — из Fallout Wiki (fandom). Для фан-сайта это обычная практика, но источник
сохранён в `cards-map.json` (`source`), чтобы можно было указать происхождение
материалов в подвале или на странице «О сайте».
