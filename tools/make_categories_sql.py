# -*- coding: utf-8 -*-
"""
make_categories_sql.py — генерация sql/73_weapons_categories.sql:
идемпотентное создание категорий каталога на новом сайте (алиасы старого).

Запуск: python3 tools/make_categories_sql.py  (из корня репозитория)
Результат: sql/73_weapons_categories.sql — выполнить в базе ОДИН РАЗ
до публикации (push ищет категории по алиасу).
"""
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (title, alias, parent_alias, description)
CATS = [
    ('Снаряжение', 'snaryazhenie', None,
     'Снаряжение Fallout 2d20: оружие, броня, еда и прочие предметы.'),
    ('Энергооружие', 'energooruzhie', 'snaryazhenie',
     'Энергооружие Fallout 2d20.'),
    ('Стрелковое оружие', 'strelkovoe-oruzhie', 'snaryazhenie',
     'Стрелковое оружие Fallout 2d20.'),
    ('Оружие ближнего боя', 'oruzhie-blizhnego-boya', 'snaryazhenie',
     'Оружие ближнего боя Fallout 2d20.'),
    ('Тяжёлое оружие', 'tyazhjoloe-oruzhie', 'snaryazhenie',
     'Тяжёлое оружие Fallout 2d20.'),
    ('Атлетическое оружие', 'atleticheskoe-oruzhie', 'snaryazhenie',
     'Атлетическое оружие Fallout 2d20.'),
    ('Взрывчатка', 'vzryvchatka', 'snaryazhenie',
     'Взрывчатка Fallout 2d20.'),
    ('Метательное оружие', 'metatelnoe-oruzhie', 'snaryazhenie',
     'Метательное оружие Fallout 2d20.'),
]

SQL = """-- ГЕНЕРАЦИЯ: 73_weapons_categories.sql — категории каталога (алиасы старого сайта).
-- Идемпотентно: категория ищется по alias+родителю; создаётся, только если нет.
-- Дерево: Снаряжение (snaryazhenie) -> 7 подкатегорий оружия.
SET NAMES utf8mb4;

-- Служебная функция смещения nested-set не нужна: сдвиги ниже построчные.

%(blocks)s

SELECT `id`, `alias`, `title` FROM #__categories WHERE `extension` = 'com_content'
  AND `alias` IN (%(aliases)s) ORDER BY `lft`;
"""


def esc(s):
    return "'" + (s or '').replace('\\', '\\\\').replace("'", "''") + "'"


def block(i, title, alias, parent_alias, descr):
    parent_cond = ("AND `parent_id` = @p%d" % (i - 1)) if parent_alias \
        else "AND `parent_id` = 1"
    s = f"""
-- ============ {title} (alias {alias}) ============
SET @p{i} := COALESCE((SELECT `id` FROM #__categories WHERE `extension` = 'com_content'
                AND `alias` = {esc(alias)} {parent_cond} LIMIT 1), 0);
SET @need{i} := IF(@p{i} = 0, 1, 0);
SET @pparent{i} := COALESCE((SELECT `id` FROM #__categories WHERE `extension` = 'com_content'
                   AND `alias` = {esc(parent_alias)} LIMIT 1), 1) IF @need{i} = 1 ELSE @p{i} END IF;
"""
    # MySQL не поддерживает IF ... END IF вне процедур — разворачиваем через CASE в SELECT
    s = f"""
-- ============ {title} (alias {alias}) ============
SET @p{i} := COALESCE((SELECT `id` FROM #__categories WHERE `extension` = 'com_content'
                AND `alias` = {esc(alias)}
                AND `parent_id` = COALESCE((SELECT `id` FROM #__categories
                    WHERE `extension` = 'com_content' AND `alias` = {esc(parent_alias)} LIMIT 1), 1)
                LIMIT 1), 0);
SET @need{i} := IF(@p{i} = 0, 1, 0);
SET @ppar{i} := COALESCE((SELECT `id` FROM #__categories WHERE `extension` = 'com_content'
                AND `alias` = {esc(parent_alias)} LIMIT 1), 1);
SET @plvl{i} := COALESCE((SELECT `level` FROM #__categories WHERE `id` = @ppar{i}), 0);
SET @ppath{i} := COALESCE((SELECT `path` FROM #__categories WHERE `id` = @ppar{i}), '');
SET @prgt{i} := (SELECT `rgt` FROM #__categories WHERE `id` = @ppar{i});
UPDATE #__categories SET `lft` = `lft` + 2 WHERE `lft` >= @prgt{i} AND `extension` = 'com_content' AND @need{i} = 1;
UPDATE #__categories SET `rgt` = `rgt` + 2 WHERE `rgt` >= @prgt{i} AND `extension` = 'com_content' AND @need{i} = 1;
INSERT INTO #__categories (`parent_id`, `lft`, `rgt`, `level`, `path`, `extension`, `title`, `alias`,
                     `note`, `description`, `published`, `checked_out`, `checked_out_time`, `access`,
                     `params`, `metadesc`, `metakey`, `metadata`, `created_user_id`, `language`, `version`, `hits`)
SELECT @ppar{i}, @prgt{i}, @prgt{i} + 1, @plvl{i} + 1, TRIM(BOTH '/' FROM CONCAT(@ppath{i}, '/', {esc(alias)})),
       'com_content', {esc(title)}, {esc(alias)}, '', {esc(descr)}, 1, 0, NULL, 1,
       '{{}}', '', '', '{{}}', 1, '*', 1, 0 FROM DUAL WHERE @need{i} = 1;
UPDATE #__categories c JOIN #__categories p ON p.`id` = c.`parent_id`
  SET c.`path` = CONCAT(p.`path`, '/', c.`alias`), c.`level` = p.`level` + 1
  WHERE c.`alias` = {esc(alias)} AND c.`extension` = 'com_content' AND @need{i} = 1;
SET @needasset{i} := (SELECT COUNT(*) FROM #__categories WHERE `alias` = {esc(alias)}
                AND `extension` = 'com_content' AND `asset_id` = 0);
SET @aparent{i} := COALESCE((SELECT `id` FROM #__assets WHERE `name` = CONCAT('com_content.category.', @ppar{i}) LIMIT 1),
                  (SELECT `id` FROM #__assets WHERE `name` = 'com_content' LIMIT 1),
                  (SELECT `id` FROM #__assets WHERE `name` = 'root.1' LIMIT 1));
SET @aprgt{i} := (SELECT `rgt` FROM #__assets WHERE `id` = @aparent{i});
UPDATE #__assets SET `lft` = `lft` + 2 WHERE `lft` >= @aprgt{i} AND @needasset{i} = 1;
UPDATE #__assets SET `rgt` = `rgt` + 2 WHERE `rgt` >= @aprgt{i} AND @needasset{i} = 1;
INSERT INTO #__assets (`parent_id`, `lft`, `rgt`, `level`, `name`, `title`, `rules`)
SELECT @aparent{i}, @aprgt{i}, @aprgt{i} + 1, (SELECT `level` FROM #__assets WHERE `id` = @aparent{i}) + 1,
       CONCAT('com_content.category.', (SELECT `id` FROM #__categories WHERE `alias` = {esc(alias)} LIMIT 1)),
       {esc(title)}, COALESCE((SELECT `rules` FROM #__assets WHERE `id` = @aparent{i}), '{{}}')
FROM DUAL WHERE @needasset{i} = 1;
UPDATE #__categories SET `asset_id` = LAST_INSERT_ID()
  WHERE `alias` = {esc(alias)} AND `extension` = 'com_content' AND `asset_id` = 0;
"""
    return s


def main():
    blocks = ''.join(block(i + 1, *c) for i, c in enumerate(CATS))
    aliases = ', '.join(esc(a) for _, a, _, _ in CATS)
    sql = SQL % {'blocks': blocks, 'aliases': aliases}
    sql = sql.replace('#__', 'jos_')
    out = os.path.join(HERE, 'sql', '73_weapons_categories.sql')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(sql)
    print('->', out, '(%d КБ)' % (len(sql.encode()) // 1024))


if __name__ == '__main__':
    main()
