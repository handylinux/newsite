-- ГЕНЕРАЦИЯ: 73_weapons_categories.sql — категории каталога (алиасы старого сайта).
-- Идемпотентно: категория ищется по alias+родителю; создаётся, только если нет.
-- Дерево: Снаряжение (snaryazhenie) -> 7 подкатегорий оружия.
SET NAMES utf8mb4;

-- Служебная функция смещения nested-set не нужна: сдвиги ниже построчные.


-- ============ Снаряжение (alias snaryazhenie) ============
SET @p1 := COALESCE((SELECT `id` FROM jos_categories WHERE `extension` = 'com_content'
                AND `alias` = 'snaryazhenie'
                AND `parent_id` = COALESCE((SELECT `id` FROM jos_categories
                    WHERE `extension` = 'com_content' AND `alias` = '' LIMIT 1), 1)
                LIMIT 1), 0);
SET @need1 := IF(@p1 = 0, 1, 0);
SET @ppar1 := COALESCE((SELECT `id` FROM jos_categories WHERE `extension` = 'com_content'
                AND `alias` = '' LIMIT 1), 1);
SET @plvl1 := COALESCE((SELECT `level` FROM jos_categories WHERE `id` = @ppar1), 0);
SET @ppath1 := COALESCE((SELECT `path` FROM jos_categories WHERE `id` = @ppar1), '');
SET @prgt1 := (SELECT `rgt` FROM jos_categories WHERE `id` = @ppar1);
UPDATE jos_categories SET `lft` = `lft` + 2 WHERE `lft` >= @prgt1 AND `extension` = 'com_content' AND @need1 = 1;
UPDATE jos_categories SET `rgt` = `rgt` + 2 WHERE `rgt` >= @prgt1 AND `extension` = 'com_content' AND @need1 = 1;
INSERT INTO jos_categories (`parent_id`, `lft`, `rgt`, `level`, `path`, `extension`, `title`, `alias`,
                     `note`, `description`, `published`, `checked_out`, `checked_out_time`, `access`,
                     `params`, `metadesc`, `metakey`, `metadata`, `created_user_id`, `language`, `version`, `hits`)
SELECT @ppar1, @prgt1, @prgt1 + 1, @plvl1 + 1, TRIM(BOTH '/' FROM CONCAT(@ppath1, '/', 'snaryazhenie')),
       'com_content', 'Снаряжение', 'snaryazhenie', '', 'Снаряжение Fallout 2d20: оружие, броня, еда и прочие предметы.', 1, 0, NULL, 1,
       '{}', '', '', '{}', 1, '*', 1, 0 FROM DUAL WHERE @need1 = 1;
UPDATE jos_categories c JOIN jos_categories p ON p.`id` = c.`parent_id`
  SET c.`path` = CONCAT(p.`path`, '/', c.`alias`), c.`level` = p.`level` + 1
  WHERE c.`alias` = 'snaryazhenie' AND c.`extension` = 'com_content' AND @need1 = 1;
SET @needasset1 := (SELECT COUNT(*) FROM jos_categories WHERE `alias` = 'snaryazhenie'
                AND `extension` = 'com_content' AND `asset_id` = 0);
SET @aparent1 := COALESCE((SELECT `id` FROM jos_assets WHERE `name` = CONCAT('com_content.category.', @ppar1) LIMIT 1),
                  (SELECT `id` FROM jos_assets WHERE `name` = 'com_content' LIMIT 1),
                  (SELECT `id` FROM jos_assets WHERE `name` = 'root.1' LIMIT 1));
SET @aprgt1 := (SELECT `rgt` FROM jos_assets WHERE `id` = @aparent1);
UPDATE jos_assets SET `lft` = `lft` + 2 WHERE `lft` >= @aprgt1 AND @needasset1 = 1;
UPDATE jos_assets SET `rgt` = `rgt` + 2 WHERE `rgt` >= @aprgt1 AND @needasset1 = 1;
INSERT INTO jos_assets (`parent_id`, `lft`, `rgt`, `level`, `name`, `title`, `rules`)
SELECT @aparent1, @aprgt1, @aprgt1 + 1, (SELECT `level` FROM jos_assets WHERE `id` = @aparent1) + 1,
       CONCAT('com_content.category.', (SELECT `id` FROM jos_categories WHERE `alias` = 'snaryazhenie' LIMIT 1)),
       'Снаряжение', COALESCE((SELECT `rules` FROM jos_assets WHERE `id` = @aparent1), '{}')
FROM DUAL WHERE @needasset1 = 1;
UPDATE jos_categories SET `asset_id` = LAST_INSERT_ID()
  WHERE `alias` = 'snaryazhenie' AND `extension` = 'com_content' AND `asset_id` = 0;

-- ============ Энергооружие (alias energooruzhie) ============
SET @p2 := COALESCE((SELECT `id` FROM jos_categories WHERE `extension` = 'com_content'
                AND `alias` = 'energooruzhie'
                AND `parent_id` = COALESCE((SELECT `id` FROM jos_categories
                    WHERE `extension` = 'com_content' AND `alias` = 'snaryazhenie' LIMIT 1), 1)
                LIMIT 1), 0);
SET @need2 := IF(@p2 = 0, 1, 0);
SET @ppar2 := COALESCE((SELECT `id` FROM jos_categories WHERE `extension` = 'com_content'
                AND `alias` = 'snaryazhenie' LIMIT 1), 1);
SET @plvl2 := COALESCE((SELECT `level` FROM jos_categories WHERE `id` = @ppar2), 0);
SET @ppath2 := COALESCE((SELECT `path` FROM jos_categories WHERE `id` = @ppar2), '');
SET @prgt2 := (SELECT `rgt` FROM jos_categories WHERE `id` = @ppar2);
UPDATE jos_categories SET `lft` = `lft` + 2 WHERE `lft` >= @prgt2 AND `extension` = 'com_content' AND @need2 = 1;
UPDATE jos_categories SET `rgt` = `rgt` + 2 WHERE `rgt` >= @prgt2 AND `extension` = 'com_content' AND @need2 = 1;
INSERT INTO jos_categories (`parent_id`, `lft`, `rgt`, `level`, `path`, `extension`, `title`, `alias`,
                     `note`, `description`, `published`, `checked_out`, `checked_out_time`, `access`,
                     `params`, `metadesc`, `metakey`, `metadata`, `created_user_id`, `language`, `version`, `hits`)
SELECT @ppar2, @prgt2, @prgt2 + 1, @plvl2 + 1, TRIM(BOTH '/' FROM CONCAT(@ppath2, '/', 'energooruzhie')),
       'com_content', 'Энергооружие', 'energooruzhie', '', 'Энергооружие Fallout 2d20.', 1, 0, NULL, 1,
       '{}', '', '', '{}', 1, '*', 1, 0 FROM DUAL WHERE @need2 = 1;
UPDATE jos_categories c JOIN jos_categories p ON p.`id` = c.`parent_id`
  SET c.`path` = CONCAT(p.`path`, '/', c.`alias`), c.`level` = p.`level` + 1
  WHERE c.`alias` = 'energooruzhie' AND c.`extension` = 'com_content' AND @need2 = 1;
SET @needasset2 := (SELECT COUNT(*) FROM jos_categories WHERE `alias` = 'energooruzhie'
                AND `extension` = 'com_content' AND `asset_id` = 0);
SET @aparent2 := COALESCE((SELECT `id` FROM jos_assets WHERE `name` = CONCAT('com_content.category.', @ppar2) LIMIT 1),
                  (SELECT `id` FROM jos_assets WHERE `name` = 'com_content' LIMIT 1),
                  (SELECT `id` FROM jos_assets WHERE `name` = 'root.1' LIMIT 1));
SET @aprgt2 := (SELECT `rgt` FROM jos_assets WHERE `id` = @aparent2);
UPDATE jos_assets SET `lft` = `lft` + 2 WHERE `lft` >= @aprgt2 AND @needasset2 = 1;
UPDATE jos_assets SET `rgt` = `rgt` + 2 WHERE `rgt` >= @aprgt2 AND @needasset2 = 1;
INSERT INTO jos_assets (`parent_id`, `lft`, `rgt`, `level`, `name`, `title`, `rules`)
SELECT @aparent2, @aprgt2, @aprgt2 + 1, (SELECT `level` FROM jos_assets WHERE `id` = @aparent2) + 1,
       CONCAT('com_content.category.', (SELECT `id` FROM jos_categories WHERE `alias` = 'energooruzhie' LIMIT 1)),
       'Энергооружие', COALESCE((SELECT `rules` FROM jos_assets WHERE `id` = @aparent2), '{}')
FROM DUAL WHERE @needasset2 = 1;
UPDATE jos_categories SET `asset_id` = LAST_INSERT_ID()
  WHERE `alias` = 'energooruzhie' AND `extension` = 'com_content' AND `asset_id` = 0;

-- ============ Стрелковое оружие (alias strelkovoe-oruzhie) ============
SET @p3 := COALESCE((SELECT `id` FROM jos_categories WHERE `extension` = 'com_content'
                AND `alias` = 'strelkovoe-oruzhie'
                AND `parent_id` = COALESCE((SELECT `id` FROM jos_categories
                    WHERE `extension` = 'com_content' AND `alias` = 'snaryazhenie' LIMIT 1), 1)
                LIMIT 1), 0);
SET @need3 := IF(@p3 = 0, 1, 0);
SET @ppar3 := COALESCE((SELECT `id` FROM jos_categories WHERE `extension` = 'com_content'
                AND `alias` = 'snaryazhenie' LIMIT 1), 1);
SET @plvl3 := COALESCE((SELECT `level` FROM jos_categories WHERE `id` = @ppar3), 0);
SET @ppath3 := COALESCE((SELECT `path` FROM jos_categories WHERE `id` = @ppar3), '');
SET @prgt3 := (SELECT `rgt` FROM jos_categories WHERE `id` = @ppar3);
UPDATE jos_categories SET `lft` = `lft` + 2 WHERE `lft` >= @prgt3 AND `extension` = 'com_content' AND @need3 = 1;
UPDATE jos_categories SET `rgt` = `rgt` + 2 WHERE `rgt` >= @prgt3 AND `extension` = 'com_content' AND @need3 = 1;
INSERT INTO jos_categories (`parent_id`, `lft`, `rgt`, `level`, `path`, `extension`, `title`, `alias`,
                     `note`, `description`, `published`, `checked_out`, `checked_out_time`, `access`,
                     `params`, `metadesc`, `metakey`, `metadata`, `created_user_id`, `language`, `version`, `hits`)
SELECT @ppar3, @prgt3, @prgt3 + 1, @plvl3 + 1, TRIM(BOTH '/' FROM CONCAT(@ppath3, '/', 'strelkovoe-oruzhie')),
       'com_content', 'Стрелковое оружие', 'strelkovoe-oruzhie', '', 'Стрелковое оружие Fallout 2d20.', 1, 0, NULL, 1,
       '{}', '', '', '{}', 1, '*', 1, 0 FROM DUAL WHERE @need3 = 1;
UPDATE jos_categories c JOIN jos_categories p ON p.`id` = c.`parent_id`
  SET c.`path` = CONCAT(p.`path`, '/', c.`alias`), c.`level` = p.`level` + 1
  WHERE c.`alias` = 'strelkovoe-oruzhie' AND c.`extension` = 'com_content' AND @need3 = 1;
SET @needasset3 := (SELECT COUNT(*) FROM jos_categories WHERE `alias` = 'strelkovoe-oruzhie'
                AND `extension` = 'com_content' AND `asset_id` = 0);
SET @aparent3 := COALESCE((SELECT `id` FROM jos_assets WHERE `name` = CONCAT('com_content.category.', @ppar3) LIMIT 1),
                  (SELECT `id` FROM jos_assets WHERE `name` = 'com_content' LIMIT 1),
                  (SELECT `id` FROM jos_assets WHERE `name` = 'root.1' LIMIT 1));
SET @aprgt3 := (SELECT `rgt` FROM jos_assets WHERE `id` = @aparent3);
UPDATE jos_assets SET `lft` = `lft` + 2 WHERE `lft` >= @aprgt3 AND @needasset3 = 1;
UPDATE jos_assets SET `rgt` = `rgt` + 2 WHERE `rgt` >= @aprgt3 AND @needasset3 = 1;
INSERT INTO jos_assets (`parent_id`, `lft`, `rgt`, `level`, `name`, `title`, `rules`)
SELECT @aparent3, @aprgt3, @aprgt3 + 1, (SELECT `level` FROM jos_assets WHERE `id` = @aparent3) + 1,
       CONCAT('com_content.category.', (SELECT `id` FROM jos_categories WHERE `alias` = 'strelkovoe-oruzhie' LIMIT 1)),
       'Стрелковое оружие', COALESCE((SELECT `rules` FROM jos_assets WHERE `id` = @aparent3), '{}')
FROM DUAL WHERE @needasset3 = 1;
UPDATE jos_categories SET `asset_id` = LAST_INSERT_ID()
  WHERE `alias` = 'strelkovoe-oruzhie' AND `extension` = 'com_content' AND `asset_id` = 0;

-- ============ Оружие ближнего боя (alias oruzhie-blizhnego-boya) ============
SET @p4 := COALESCE((SELECT `id` FROM jos_categories WHERE `extension` = 'com_content'
                AND `alias` = 'oruzhie-blizhnego-boya'
                AND `parent_id` = COALESCE((SELECT `id` FROM jos_categories
                    WHERE `extension` = 'com_content' AND `alias` = 'snaryazhenie' LIMIT 1), 1)
                LIMIT 1), 0);
SET @need4 := IF(@p4 = 0, 1, 0);
SET @ppar4 := COALESCE((SELECT `id` FROM jos_categories WHERE `extension` = 'com_content'
                AND `alias` = 'snaryazhenie' LIMIT 1), 1);
SET @plvl4 := COALESCE((SELECT `level` FROM jos_categories WHERE `id` = @ppar4), 0);
SET @ppath4 := COALESCE((SELECT `path` FROM jos_categories WHERE `id` = @ppar4), '');
SET @prgt4 := (SELECT `rgt` FROM jos_categories WHERE `id` = @ppar4);
UPDATE jos_categories SET `lft` = `lft` + 2 WHERE `lft` >= @prgt4 AND `extension` = 'com_content' AND @need4 = 1;
UPDATE jos_categories SET `rgt` = `rgt` + 2 WHERE `rgt` >= @prgt4 AND `extension` = 'com_content' AND @need4 = 1;
INSERT INTO jos_categories (`parent_id`, `lft`, `rgt`, `level`, `path`, `extension`, `title`, `alias`,
                     `note`, `description`, `published`, `checked_out`, `checked_out_time`, `access`,
                     `params`, `metadesc`, `metakey`, `metadata`, `created_user_id`, `language`, `version`, `hits`)
SELECT @ppar4, @prgt4, @prgt4 + 1, @plvl4 + 1, TRIM(BOTH '/' FROM CONCAT(@ppath4, '/', 'oruzhie-blizhnego-boya')),
       'com_content', 'Оружие ближнего боя', 'oruzhie-blizhnego-boya', '', 'Оружие ближнего боя Fallout 2d20.', 1, 0, NULL, 1,
       '{}', '', '', '{}', 1, '*', 1, 0 FROM DUAL WHERE @need4 = 1;
UPDATE jos_categories c JOIN jos_categories p ON p.`id` = c.`parent_id`
  SET c.`path` = CONCAT(p.`path`, '/', c.`alias`), c.`level` = p.`level` + 1
  WHERE c.`alias` = 'oruzhie-blizhnego-boya' AND c.`extension` = 'com_content' AND @need4 = 1;
SET @needasset4 := (SELECT COUNT(*) FROM jos_categories WHERE `alias` = 'oruzhie-blizhnego-boya'
                AND `extension` = 'com_content' AND `asset_id` = 0);
SET @aparent4 := COALESCE((SELECT `id` FROM jos_assets WHERE `name` = CONCAT('com_content.category.', @ppar4) LIMIT 1),
                  (SELECT `id` FROM jos_assets WHERE `name` = 'com_content' LIMIT 1),
                  (SELECT `id` FROM jos_assets WHERE `name` = 'root.1' LIMIT 1));
SET @aprgt4 := (SELECT `rgt` FROM jos_assets WHERE `id` = @aparent4);
UPDATE jos_assets SET `lft` = `lft` + 2 WHERE `lft` >= @aprgt4 AND @needasset4 = 1;
UPDATE jos_assets SET `rgt` = `rgt` + 2 WHERE `rgt` >= @aprgt4 AND @needasset4 = 1;
INSERT INTO jos_assets (`parent_id`, `lft`, `rgt`, `level`, `name`, `title`, `rules`)
SELECT @aparent4, @aprgt4, @aprgt4 + 1, (SELECT `level` FROM jos_assets WHERE `id` = @aparent4) + 1,
       CONCAT('com_content.category.', (SELECT `id` FROM jos_categories WHERE `alias` = 'oruzhie-blizhnego-boya' LIMIT 1)),
       'Оружие ближнего боя', COALESCE((SELECT `rules` FROM jos_assets WHERE `id` = @aparent4), '{}')
FROM DUAL WHERE @needasset4 = 1;
UPDATE jos_categories SET `asset_id` = LAST_INSERT_ID()
  WHERE `alias` = 'oruzhie-blizhnego-boya' AND `extension` = 'com_content' AND `asset_id` = 0;

-- ============ Тяжёлое оружие (alias tyazhjoloe-oruzhie) ============
SET @p5 := COALESCE((SELECT `id` FROM jos_categories WHERE `extension` = 'com_content'
                AND `alias` = 'tyazhjoloe-oruzhie'
                AND `parent_id` = COALESCE((SELECT `id` FROM jos_categories
                    WHERE `extension` = 'com_content' AND `alias` = 'snaryazhenie' LIMIT 1), 1)
                LIMIT 1), 0);
SET @need5 := IF(@p5 = 0, 1, 0);
SET @ppar5 := COALESCE((SELECT `id` FROM jos_categories WHERE `extension` = 'com_content'
                AND `alias` = 'snaryazhenie' LIMIT 1), 1);
SET @plvl5 := COALESCE((SELECT `level` FROM jos_categories WHERE `id` = @ppar5), 0);
SET @ppath5 := COALESCE((SELECT `path` FROM jos_categories WHERE `id` = @ppar5), '');
SET @prgt5 := (SELECT `rgt` FROM jos_categories WHERE `id` = @ppar5);
UPDATE jos_categories SET `lft` = `lft` + 2 WHERE `lft` >= @prgt5 AND `extension` = 'com_content' AND @need5 = 1;
UPDATE jos_categories SET `rgt` = `rgt` + 2 WHERE `rgt` >= @prgt5 AND `extension` = 'com_content' AND @need5 = 1;
INSERT INTO jos_categories (`parent_id`, `lft`, `rgt`, `level`, `path`, `extension`, `title`, `alias`,
                     `note`, `description`, `published`, `checked_out`, `checked_out_time`, `access`,
                     `params`, `metadesc`, `metakey`, `metadata`, `created_user_id`, `language`, `version`, `hits`)
SELECT @ppar5, @prgt5, @prgt5 + 1, @plvl5 + 1, TRIM(BOTH '/' FROM CONCAT(@ppath5, '/', 'tyazhjoloe-oruzhie')),
       'com_content', 'Тяжёлое оружие', 'tyazhjoloe-oruzhie', '', 'Тяжёлое оружие Fallout 2d20.', 1, 0, NULL, 1,
       '{}', '', '', '{}', 1, '*', 1, 0 FROM DUAL WHERE @need5 = 1;
UPDATE jos_categories c JOIN jos_categories p ON p.`id` = c.`parent_id`
  SET c.`path` = CONCAT(p.`path`, '/', c.`alias`), c.`level` = p.`level` + 1
  WHERE c.`alias` = 'tyazhjoloe-oruzhie' AND c.`extension` = 'com_content' AND @need5 = 1;
SET @needasset5 := (SELECT COUNT(*) FROM jos_categories WHERE `alias` = 'tyazhjoloe-oruzhie'
                AND `extension` = 'com_content' AND `asset_id` = 0);
SET @aparent5 := COALESCE((SELECT `id` FROM jos_assets WHERE `name` = CONCAT('com_content.category.', @ppar5) LIMIT 1),
                  (SELECT `id` FROM jos_assets WHERE `name` = 'com_content' LIMIT 1),
                  (SELECT `id` FROM jos_assets WHERE `name` = 'root.1' LIMIT 1));
SET @aprgt5 := (SELECT `rgt` FROM jos_assets WHERE `id` = @aparent5);
UPDATE jos_assets SET `lft` = `lft` + 2 WHERE `lft` >= @aprgt5 AND @needasset5 = 1;
UPDATE jos_assets SET `rgt` = `rgt` + 2 WHERE `rgt` >= @aprgt5 AND @needasset5 = 1;
INSERT INTO jos_assets (`parent_id`, `lft`, `rgt`, `level`, `name`, `title`, `rules`)
SELECT @aparent5, @aprgt5, @aprgt5 + 1, (SELECT `level` FROM jos_assets WHERE `id` = @aparent5) + 1,
       CONCAT('com_content.category.', (SELECT `id` FROM jos_categories WHERE `alias` = 'tyazhjoloe-oruzhie' LIMIT 1)),
       'Тяжёлое оружие', COALESCE((SELECT `rules` FROM jos_assets WHERE `id` = @aparent5), '{}')
FROM DUAL WHERE @needasset5 = 1;
UPDATE jos_categories SET `asset_id` = LAST_INSERT_ID()
  WHERE `alias` = 'tyazhjoloe-oruzhie' AND `extension` = 'com_content' AND `asset_id` = 0;

-- ============ Атлетическое оружие (alias atleticheskoe-oruzhie) ============
SET @p6 := COALESCE((SELECT `id` FROM jos_categories WHERE `extension` = 'com_content'
                AND `alias` = 'atleticheskoe-oruzhie'
                AND `parent_id` = COALESCE((SELECT `id` FROM jos_categories
                    WHERE `extension` = 'com_content' AND `alias` = 'snaryazhenie' LIMIT 1), 1)
                LIMIT 1), 0);
SET @need6 := IF(@p6 = 0, 1, 0);
SET @ppar6 := COALESCE((SELECT `id` FROM jos_categories WHERE `extension` = 'com_content'
                AND `alias` = 'snaryazhenie' LIMIT 1), 1);
SET @plvl6 := COALESCE((SELECT `level` FROM jos_categories WHERE `id` = @ppar6), 0);
SET @ppath6 := COALESCE((SELECT `path` FROM jos_categories WHERE `id` = @ppar6), '');
SET @prgt6 := (SELECT `rgt` FROM jos_categories WHERE `id` = @ppar6);
UPDATE jos_categories SET `lft` = `lft` + 2 WHERE `lft` >= @prgt6 AND `extension` = 'com_content' AND @need6 = 1;
UPDATE jos_categories SET `rgt` = `rgt` + 2 WHERE `rgt` >= @prgt6 AND `extension` = 'com_content' AND @need6 = 1;
INSERT INTO jos_categories (`parent_id`, `lft`, `rgt`, `level`, `path`, `extension`, `title`, `alias`,
                     `note`, `description`, `published`, `checked_out`, `checked_out_time`, `access`,
                     `params`, `metadesc`, `metakey`, `metadata`, `created_user_id`, `language`, `version`, `hits`)
SELECT @ppar6, @prgt6, @prgt6 + 1, @plvl6 + 1, TRIM(BOTH '/' FROM CONCAT(@ppath6, '/', 'atleticheskoe-oruzhie')),
       'com_content', 'Атлетическое оружие', 'atleticheskoe-oruzhie', '', 'Атлетическое оружие Fallout 2d20.', 1, 0, NULL, 1,
       '{}', '', '', '{}', 1, '*', 1, 0 FROM DUAL WHERE @need6 = 1;
UPDATE jos_categories c JOIN jos_categories p ON p.`id` = c.`parent_id`
  SET c.`path` = CONCAT(p.`path`, '/', c.`alias`), c.`level` = p.`level` + 1
  WHERE c.`alias` = 'atleticheskoe-oruzhie' AND c.`extension` = 'com_content' AND @need6 = 1;
SET @needasset6 := (SELECT COUNT(*) FROM jos_categories WHERE `alias` = 'atleticheskoe-oruzhie'
                AND `extension` = 'com_content' AND `asset_id` = 0);
SET @aparent6 := COALESCE((SELECT `id` FROM jos_assets WHERE `name` = CONCAT('com_content.category.', @ppar6) LIMIT 1),
                  (SELECT `id` FROM jos_assets WHERE `name` = 'com_content' LIMIT 1),
                  (SELECT `id` FROM jos_assets WHERE `name` = 'root.1' LIMIT 1));
SET @aprgt6 := (SELECT `rgt` FROM jos_assets WHERE `id` = @aparent6);
UPDATE jos_assets SET `lft` = `lft` + 2 WHERE `lft` >= @aprgt6 AND @needasset6 = 1;
UPDATE jos_assets SET `rgt` = `rgt` + 2 WHERE `rgt` >= @aprgt6 AND @needasset6 = 1;
INSERT INTO jos_assets (`parent_id`, `lft`, `rgt`, `level`, `name`, `title`, `rules`)
SELECT @aparent6, @aprgt6, @aprgt6 + 1, (SELECT `level` FROM jos_assets WHERE `id` = @aparent6) + 1,
       CONCAT('com_content.category.', (SELECT `id` FROM jos_categories WHERE `alias` = 'atleticheskoe-oruzhie' LIMIT 1)),
       'Атлетическое оружие', COALESCE((SELECT `rules` FROM jos_assets WHERE `id` = @aparent6), '{}')
FROM DUAL WHERE @needasset6 = 1;
UPDATE jos_categories SET `asset_id` = LAST_INSERT_ID()
  WHERE `alias` = 'atleticheskoe-oruzhie' AND `extension` = 'com_content' AND `asset_id` = 0;

-- ============ Взрывчатка (alias vzryvchatka) ============
SET @p7 := COALESCE((SELECT `id` FROM jos_categories WHERE `extension` = 'com_content'
                AND `alias` = 'vzryvchatka'
                AND `parent_id` = COALESCE((SELECT `id` FROM jos_categories
                    WHERE `extension` = 'com_content' AND `alias` = 'snaryazhenie' LIMIT 1), 1)
                LIMIT 1), 0);
SET @need7 := IF(@p7 = 0, 1, 0);
SET @ppar7 := COALESCE((SELECT `id` FROM jos_categories WHERE `extension` = 'com_content'
                AND `alias` = 'snaryazhenie' LIMIT 1), 1);
SET @plvl7 := COALESCE((SELECT `level` FROM jos_categories WHERE `id` = @ppar7), 0);
SET @ppath7 := COALESCE((SELECT `path` FROM jos_categories WHERE `id` = @ppar7), '');
SET @prgt7 := (SELECT `rgt` FROM jos_categories WHERE `id` = @ppar7);
UPDATE jos_categories SET `lft` = `lft` + 2 WHERE `lft` >= @prgt7 AND `extension` = 'com_content' AND @need7 = 1;
UPDATE jos_categories SET `rgt` = `rgt` + 2 WHERE `rgt` >= @prgt7 AND `extension` = 'com_content' AND @need7 = 1;
INSERT INTO jos_categories (`parent_id`, `lft`, `rgt`, `level`, `path`, `extension`, `title`, `alias`,
                     `note`, `description`, `published`, `checked_out`, `checked_out_time`, `access`,
                     `params`, `metadesc`, `metakey`, `metadata`, `created_user_id`, `language`, `version`, `hits`)
SELECT @ppar7, @prgt7, @prgt7 + 1, @plvl7 + 1, TRIM(BOTH '/' FROM CONCAT(@ppath7, '/', 'vzryvchatka')),
       'com_content', 'Взрывчатка', 'vzryvchatka', '', 'Взрывчатка Fallout 2d20.', 1, 0, NULL, 1,
       '{}', '', '', '{}', 1, '*', 1, 0 FROM DUAL WHERE @need7 = 1;
UPDATE jos_categories c JOIN jos_categories p ON p.`id` = c.`parent_id`
  SET c.`path` = CONCAT(p.`path`, '/', c.`alias`), c.`level` = p.`level` + 1
  WHERE c.`alias` = 'vzryvchatka' AND c.`extension` = 'com_content' AND @need7 = 1;
SET @needasset7 := (SELECT COUNT(*) FROM jos_categories WHERE `alias` = 'vzryvchatka'
                AND `extension` = 'com_content' AND `asset_id` = 0);
SET @aparent7 := COALESCE((SELECT `id` FROM jos_assets WHERE `name` = CONCAT('com_content.category.', @ppar7) LIMIT 1),
                  (SELECT `id` FROM jos_assets WHERE `name` = 'com_content' LIMIT 1),
                  (SELECT `id` FROM jos_assets WHERE `name` = 'root.1' LIMIT 1));
SET @aprgt7 := (SELECT `rgt` FROM jos_assets WHERE `id` = @aparent7);
UPDATE jos_assets SET `lft` = `lft` + 2 WHERE `lft` >= @aprgt7 AND @needasset7 = 1;
UPDATE jos_assets SET `rgt` = `rgt` + 2 WHERE `rgt` >= @aprgt7 AND @needasset7 = 1;
INSERT INTO jos_assets (`parent_id`, `lft`, `rgt`, `level`, `name`, `title`, `rules`)
SELECT @aparent7, @aprgt7, @aprgt7 + 1, (SELECT `level` FROM jos_assets WHERE `id` = @aparent7) + 1,
       CONCAT('com_content.category.', (SELECT `id` FROM jos_categories WHERE `alias` = 'vzryvchatka' LIMIT 1)),
       'Взрывчатка', COALESCE((SELECT `rules` FROM jos_assets WHERE `id` = @aparent7), '{}')
FROM DUAL WHERE @needasset7 = 1;
UPDATE jos_categories SET `asset_id` = LAST_INSERT_ID()
  WHERE `alias` = 'vzryvchatka' AND `extension` = 'com_content' AND `asset_id` = 0;

-- ============ Метательное оружие (alias metatelnoe-oruzhie) ============
SET @p8 := COALESCE((SELECT `id` FROM jos_categories WHERE `extension` = 'com_content'
                AND `alias` = 'metatelnoe-oruzhie'
                AND `parent_id` = COALESCE((SELECT `id` FROM jos_categories
                    WHERE `extension` = 'com_content' AND `alias` = 'snaryazhenie' LIMIT 1), 1)
                LIMIT 1), 0);
SET @need8 := IF(@p8 = 0, 1, 0);
SET @ppar8 := COALESCE((SELECT `id` FROM jos_categories WHERE `extension` = 'com_content'
                AND `alias` = 'snaryazhenie' LIMIT 1), 1);
SET @plvl8 := COALESCE((SELECT `level` FROM jos_categories WHERE `id` = @ppar8), 0);
SET @ppath8 := COALESCE((SELECT `path` FROM jos_categories WHERE `id` = @ppar8), '');
SET @prgt8 := (SELECT `rgt` FROM jos_categories WHERE `id` = @ppar8);
UPDATE jos_categories SET `lft` = `lft` + 2 WHERE `lft` >= @prgt8 AND `extension` = 'com_content' AND @need8 = 1;
UPDATE jos_categories SET `rgt` = `rgt` + 2 WHERE `rgt` >= @prgt8 AND `extension` = 'com_content' AND @need8 = 1;
INSERT INTO jos_categories (`parent_id`, `lft`, `rgt`, `level`, `path`, `extension`, `title`, `alias`,
                     `note`, `description`, `published`, `checked_out`, `checked_out_time`, `access`,
                     `params`, `metadesc`, `metakey`, `metadata`, `created_user_id`, `language`, `version`, `hits`)
SELECT @ppar8, @prgt8, @prgt8 + 1, @plvl8 + 1, TRIM(BOTH '/' FROM CONCAT(@ppath8, '/', 'metatelnoe-oruzhie')),
       'com_content', 'Метательное оружие', 'metatelnoe-oruzhie', '', 'Метательное оружие Fallout 2d20.', 1, 0, NULL, 1,
       '{}', '', '', '{}', 1, '*', 1, 0 FROM DUAL WHERE @need8 = 1;
UPDATE jos_categories c JOIN jos_categories p ON p.`id` = c.`parent_id`
  SET c.`path` = CONCAT(p.`path`, '/', c.`alias`), c.`level` = p.`level` + 1
  WHERE c.`alias` = 'metatelnoe-oruzhie' AND c.`extension` = 'com_content' AND @need8 = 1;
SET @needasset8 := (SELECT COUNT(*) FROM jos_categories WHERE `alias` = 'metatelnoe-oruzhie'
                AND `extension` = 'com_content' AND `asset_id` = 0);
SET @aparent8 := COALESCE((SELECT `id` FROM jos_assets WHERE `name` = CONCAT('com_content.category.', @ppar8) LIMIT 1),
                  (SELECT `id` FROM jos_assets WHERE `name` = 'com_content' LIMIT 1),
                  (SELECT `id` FROM jos_assets WHERE `name` = 'root.1' LIMIT 1));
SET @aprgt8 := (SELECT `rgt` FROM jos_assets WHERE `id` = @aparent8);
UPDATE jos_assets SET `lft` = `lft` + 2 WHERE `lft` >= @aprgt8 AND @needasset8 = 1;
UPDATE jos_assets SET `rgt` = `rgt` + 2 WHERE `rgt` >= @aprgt8 AND @needasset8 = 1;
INSERT INTO jos_assets (`parent_id`, `lft`, `rgt`, `level`, `name`, `title`, `rules`)
SELECT @aparent8, @aprgt8, @aprgt8 + 1, (SELECT `level` FROM jos_assets WHERE `id` = @aparent8) + 1,
       CONCAT('com_content.category.', (SELECT `id` FROM jos_categories WHERE `alias` = 'metatelnoe-oruzhie' LIMIT 1)),
       'Метательное оружие', COALESCE((SELECT `rules` FROM jos_assets WHERE `id` = @aparent8), '{}')
FROM DUAL WHERE @needasset8 = 1;
UPDATE jos_categories SET `asset_id` = LAST_INSERT_ID()
  WHERE `alias` = 'metatelnoe-oruzhie' AND `extension` = 'com_content' AND `asset_id` = 0;


SELECT `id`, `alias`, `title` FROM jos_categories WHERE `extension` = 'com_content'
  AND `alias` IN ('snaryazhenie', 'energooruzhie', 'strelkovoe-oruzhie', 'oruzhie-blizhnego-boya', 'tyazhjoloe-oruzhie', 'atleticheskoe-oruzhie', 'vzryvchatka', 'metatelnoe-oruzhie') ORDER BY `lft`;
