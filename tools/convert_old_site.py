#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_old_site.py — пропатчить СТАРЫЙ сайт (fallout-2d20.ru) под SP Page Builder 7.

Проблема: на старом сайте стоит SPPB 7.0.0-beta2, а 304 страницы остались в формате
5.0.10 (+ 10 в 5.6.1, 5 в 6.x). Семёрка такой контент не читает: редактор пишет
«no response», а на фронте секции получают sppb-hidden-* — страницы пустые.
Именно поэтому работал только дамп `jos_content`, а тела статей «были пустыми»
(там лежал `text = '[]'`, а контент — в колонке `content`).

Что делает: берёт выгрузку tools/sppb_export.php (gz-JSONL: id, version, base64(content)),
прогоняет каждую страницу через штатный конвертер migration/convert5to7.py и пишет
SQL: content = base64 без экранирования, text = '[]', version = '7.0.0-beta2'.

Запуск:
  python3 tools/convert_old_site.py /tmp/sppb_old.jsonl.gz -o /tmp/old_site_convert.sql
"""
import argparse
import base64
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parent / 'migration'))
from convert5to7 import convert_page, finalize          # noqa: E402

TARGET_VERSION = '7.0.0-beta2'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('jsonl_gz')
    ap.add_argument('-o', '--out', default='/tmp/old_site_convert.sql')
    args = ap.parse_args()

    done = skipped = failed = 0
    lines = []
    with gzip.open(args.jsonl_gz, 'rt', encoding='utf-8') as f:
        for line in f:
            rec = json.loads(line)
            if rec.get('version') == TARGET_VERSION:
                skipped += 1
                continue
            raw = base64.b64decode(rec['content']).decode('utf-8')
            try:
                page = json.loads(raw)
                conv = convert_page(page)
                content, text, version = finalize(conv)
            except Exception as e:                       # страницу не трогаем, чтобы не сломать
                failed += 1
                print('  ✗ id=%s: %s' % (rec['id'], e), file=sys.stderr)
                continue
            b64 = base64.b64encode(content.encode('utf-8')).decode('ascii')
            lines.append(
                "UPDATE `jos_sppagebuilder` SET `content` = CAST(FROM_BASE64('%s') AS CHAR CHARACTER SET utf8mb4),"
                " `text` = '[]', `version` = '%s' WHERE `id` = %d;\n" % (b64, version, rec['id']))
            done += 1

    Path(args.out).write_text(''.join(lines), encoding='utf-8')
    print('сконвертировано: %d | уже 7.x: %d | ошибок: %d → %s (%.1f МБ)'
          % (done, skipped, failed, args.out, Path(args.out).stat().st_size / 1e6))


if __name__ == '__main__':
    main()
