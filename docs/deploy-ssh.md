# Доступ к серверу и деплой

## Что есть

| | |
|---|---|
| Хост | `91.201.52.233` (h33.netangels.ru), порт 22 |
| Логин | `c54016` |
| Ключ | `~/.ssh/deploy_ed25519` (приватный, вне репозитория), публичный добавлен в панель |
| Корень сайта | `/home/c54016/fallout2d20.na4u.ru/www` |
| Шаблон | `templates/shaper_helixultimate/css/custom.css` (бэкапы `custom.css.bak-<дата>-<время>`) |
| PHP / MySQL | `php 8.3` (CLI), `php cli/joomla.php`, `mysql` |

## Обёртка `tools/server.sh`

```bash
./tools/server.sh ssh 'команда на сервере'
./tools/server.sh sql 'SELECT id, alias FROM jos_content LIMIT 5'
./tools/server.sh put assets/origins-article.css /tmp/x.css
./tools/server.sh get /path/on/server ./local-file
./tools/server.sh css          # залить хвост origins-article.css в custom.css с бэкапом
```

SQL идёт через `tools/_q.php`: креды берутся из `configuration.php` на сервере,
пароли в репозиторий и в чат не попадают.

## Что уже сделано на сервере

- `origins-article.css` дописан в `custom.css` (31 146 → 35 306 Б, бэкап рядом);
- четыре статьи происхождений перезалиты **без** `<style>` — стили теперь из шаблона;
- кэш Joomla очищен (`php cli/joomla.php cache:clean`);
- SPPB-записи этих материалов (`jos_sppagebuilder`: 209/337/344/347) уже
  `published=0` — старый SPPB-контент не мешает.

## Маршруты (SEF)

`/origins` — это пункт меню 148 (`secondmenu`), он ведёт на **категорию 17**
(«Игровые фракции»), а наши статьи лежат в категории **27** («Происхождения»).
Поэтому `/origins/<alias>` для них 404. Чтобы получить красивые адреса, нужны
дочерние пункты меню под 148 с типом «Материал» (alias = alias статьи).
