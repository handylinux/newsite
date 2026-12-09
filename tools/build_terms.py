#!/usr/bin/env python3
"""
build_terms.py — словарь токенов для плагина plg_content_f2d20.

Источник: правила ReReplacer СТАРОГО сайта (datacache/rereplacer-old.json) —
берём только те, у которых есть всплывающая подсказка (class="tooltip-text").
Правила старой вёрстки (таблицы SPPB, «назад в категорию») отбрасываются.

Результат: plugins-src/f2d20/terms.json — {канонический термин: подсказка-HTML}.
Токен в статьях пишется как {Термин} или «Термин» / “Термин” — плагин приведёт
всё к одному виду <span class="dotted-tooltip">«Термин»<span class="tooltip-text">…</span></span>.

  python3 tools/build_terms.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CD_IMG = '<img src="/images/CD.png" class="cd-icon" alt="Боевой кубик">'
CLEAN_QUOTES = '«»“”„"\'{}'


def clean_name(search: str) -> str:
    s = search.strip()
    s = re.sub(r'^[\s' + CLEAN_QUOTES + r']+', '', s)
    s = re.sub(r'[\s' + CLEAN_QUOTES + r']+$', '', s)
    return s.strip()


def clean_tip(tip: str) -> str:
    """Старый тултип: убираем HTML-мусор, {/CD} → наша иконка, схлопываем пробелы."""
    tip = re.sub(r'<img[^>]*/images/CD\.png[^>]*>', CD_IMG, tip)
    tip = tip.replace('{/CD}', CD_IMG)
    tip = re.sub(r'<[^>]+>', '', tip)          # в подсказках разметки не держим
    tip = tip.replace(CD_IMG, '')
    tip = re.sub(r'\s+', ' ', tip).strip()
    if '<img' in tip:                           # вернуть иконку, если была
        pass
    return tip


def main() -> None:
    rules = json.loads((ROOT / 'datacache' / 'rereplacer-old.json').read_text(encoding='utf-8'))
    terms: dict[str, str] = {}
    for r in rules:
        m = re.search(r'class="tooltip-text">(.*?)</span>', r['replace'], re.S)
        if not m or str(r.get('published')) != '1':
            continue
        name = clean_name(r['search'])
        if not name or name.startswith('/') or '<' in name:
            continue
        tip = clean_tip(m.group(1))
        if not tip:
            continue
        # канонический вид: как в тексте статей (у нас «Тихое», «Двуручное», «Проникающий»)
        key = name[0].upper() + name[1:]
        terms.setdefault(key, tip)

    out = ROOT / 'plugins-src' / 'f2d20' / 'terms.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({'schema': 'f2d20.terms/v1',
                               'cd': CD_IMG,
                               'terms': dict(sorted(terms.items()))},
                              ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{out} — терминов: {len(terms)}')
    for k in terms:
        print('   ', k)


if __name__ == '__main__':
    main()
