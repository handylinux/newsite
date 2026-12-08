#!/usr/bin/env python3
"""
build_rereplacer_report.py — из datacache/rereplacer-terms.json собирает
docs/rereplacer-terms.md (таблица «токен → куда ведёт»).

Запуск: python3 tools/build_rereplacer_report.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'datacache' / 'rereplacer-terms.json'
DST = ROOT / 'docs' / 'rereplacer-terms.md'

LANG = {'bos': 'Братство Стали', 'dikar': 'Дикарь', 'nkr': 'Житель НКР', 'minitmen': 'Минитмен'}
GLYPH = {'ok': '✅ ok', 'planned': '🟡 planned', 'missing': '❌ missing', 'unresolved': '⚠️ unresolved'}


def main():
    d = json.load(SRC.open(encoding='utf-8'))
    rules = sorted(d['rules'], key=lambda r: (r['kind'], r['token'].lower()))
    arts = sorted({a for r in rules for a in r.get('used_in', [])},
                  key=lambda a: list(LANG).index(a) if a in LANG else 99)

    lines = [
        '# Токены ReReplacer — справочник',
        '',
        'Источник: [`datacache/rereplacer-terms.json`](../datacache/rereplacer-terms.json) · правил: %d  ' % len(rules),
        'Готово статей: %s' % ', '.join(LANG.get(a, a) for a in arts),
        '',
        'Пересобрать: `python3 tools/build_rereplacer_report.py`',
        '',
        '| # | Токен | Тип | Куда ведёт | Состояние | Где встречается | Примечание |',
        '|---|---|---|---|---|---|---|',
    ]
    for n, r in enumerate(rules, 1):
        tgt = r.get('target_title') or ''
        if r.get('url'):
            tgt = (tgt + ' — ' if tgt else '') + '`%s`' % r['url']
        tgt = tgt or '—'
        where = ', '.join(LANG.get(a, a) for a in r.get('used_in', [])) or '—'
        lines.append('| %d | `%s` | %s | %s | %s | %s | %s |' % (
            n, r['token'], r['kind'], tgt, GLYPH.get(r['status'], r['status']),
            where, (r.get('note') or '').replace('|', '/')))

    lines += [
        '',
        '## Правила',
        '',
        '- `armor_rule` — ссылка всегда на ТИП брони (Боевая / Кожаная / Деревянная), детали внутри статьи.',
        '- `ammo_rule` — патроны, заряды и стрелы не оборачиваются.',
        '- Падежные формы — отдельные правила с общим `target_title`.',
        '- `used_in` — в каких происхождениях токен уже стоит.',
        '',
        '## Как применим скопом',
        '',
        '1. Скрипт читает `datacache/rereplacer-terms.json`.',
        '2. Для `ok` и `planned` генерит правила ReReplacer: `search` = `{токен}`, `replace` = `<a href="/…">токен</a>`,',
        '   area = `body`, `casesensitive` = 0, `enable_in_content` = 1 — как в правиле «Кубик».',
        '3. `missing` / `unresolved` в SQL не попадают, пока не появятся статьи или не сойдутся названия.',
        '',
    ]
    DST.write_text('\n'.join(lines), encoding='utf-8')
    print('правил: %d -> %s' % (len(rules), DST.relative_to(ROOT)))


if __name__ == '__main__':
    main()
