# -*- coding: utf-8 -*-
"""
joomla_dump.py — чтение дампа Joomla (mysqldump) без MySQL.

Зачем: почти все скрипты миграции раньше требовали запуска php на сервере
(`tools/server.sh sql ...`) или живой базы. Для индекса каталога и проверки
статей достаточно дампа: в репозитории лежит `c54016_fallout_2d20_ru.sql.gz`
(старый сайт, 5,5 МБ, он выключен, но данные на месте).

Модуль только читает: ничего не пишет в БД и не правит файлы.

    from joomla_dump import Dump
    d = Dump()                      # env F2D20_DUMP или файл в корне репозитория
    d.categories()                  # {id: {id, parent_id, title, alias, path, published, level}}
    d.category_path(28)             # ['snaryazhenie', 'eda']
    d.articles()                    # [{id, catid, title, alias, introtext, fulltext, state}]
    d.menu()                        # [{id, alias, path, link, published, type}]
    d.rereplacer()                  # [{name, search, replace, published, params}]

CLI (посмотреть, что внутри):

    python3 tools/joomla_dump.py --stats
    python3 tools/joomla_dump.py --categories
    python3 tools/joomla_dump.py --articles --cat eda
    python3 tools/joomla_dump.py --tokens          # все {токены} в статьях
"""
import gzip
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DUMP = os.path.join(ROOT, 'c54016_fallout_2d20_ru.sql.gz')

# MySQL-экранирование в строках дампа
_ESC = {'n': '\n', 'r': '\r', 't': '\t', '0': '\0', 'Z': '\x1a', 'b': '\b'}


def _read_values(s, i):
    """Разбор списка VALUES начиная с '(' — генератор списков значений.

    Понимает многострочные INSERT extended (VALUES (..),(..),..;).
    Числа возвращает строкой, NULL — как None, строки — раскрытыми.
    """
    n = len(s)
    while i < n:
        while i < n and s[i] in ' \n\r\t,;':
            i += 1
        if i >= n or s[i] != '(':
            return
        i += 1
        vals = []
        while True:
            while i < n and s[i] in ' \n\r\t':
                i += 1
            if i >= n:
                return
            if s[i] == "'":
                i += 1
                buf = []
                while i < n:
                    c = s[i]
                    if c == '\\' and i + 1 < n:
                        buf.append(_ESC.get(s[i + 1], s[i + 1]))
                        i += 2
                        continue
                    if c == "'":
                        i += 1
                        break
                    buf.append(c)
                    i += 1
                vals.append(''.join(buf))
            else:
                j = i
                while i < n and s[i] not in ',)':
                    i += 1
                tok = s[j:i].strip()
                vals.append(None if tok.upper() == 'NULL' else tok)
            while i < n and s[i] in ' \n\r\t':
                i += 1
            if i < n and s[i] == ',':
                i += 1
                continue
            if i < n and s[i] == ')':
                i += 1
                break
            return
        yield vals
        while i < n and s[i] in ' \n\r\t,':
            i += 1
        if i >= n or s[i] == ';':
            return
        if s[i] != '(':
            return


class Dump(object):
    """Ленивое чтение дампа: файл в память один раз, таблицы — по запросу."""

    def __init__(self, path=None):
        self.path = path or os.environ.get('F2D20_DUMP') or DEFAULT_DUMP
        if not os.path.isfile(self.path):
            raise IOError('дамп не найден: %s (передайте путь или env F2D20_DUMP)' % self.path)
        self._raw = None
        self._tables = {}

    # ------------------------------------------------------------- сырьё ---
    def _text(self):
        if self._raw is None:
            opener = gzip.open if self.path.endswith('.gz') else open
            with opener(self.path, 'rt', encoding='utf-8', errors='replace') as fh:
                self._raw = fh.read()
        return self._raw

    def columns(self, table):
        """Имена колонок из CREATE TABLE (в дампе они есть всегда)."""
        m = re.search(r'CREATE TABLE `%s` \((.*?)\n\)\s*ENGINE' % re.escape(table),
                      self._text(), re.S)
        if not m:
            return []
        return re.findall(r'^\s*`([a-z0-9_]+)`', m.group(1), re.M)

    def rows(self, table):
        """Сырые строки таблицы (списки значений)."""
        if table in self._tables:
            return self._tables[table]
        text = self._text()
        out = []
        for m in re.finditer(r'INSERT INTO `%s` VALUES ' % re.escape(table), text):
            out.extend(_read_values(text, m.end()))
        self._tables[table] = out
        return out

    def records(self, table):
        """Строки таблицы как словари по именам колонок."""
        cols = self.columns(table)
        if not cols:
            return []
        return [dict(zip(cols, r)) for r in self.rows(table)]

    # ---------------------------------------------------------- сущности ---
    def categories(self):
        """{id: {...}} — только com_content, с вычисленным путём алиасов."""
        key = '_categories'
        if key in self._tables:
            return self._tables[key]
        out = {}
        for r in self.records('jos_categories'):
            try:
                cid = int(r['id'])
            except (TypeError, ValueError):
                continue
            out[cid] = {
                'id': cid,
                'parent_id': int(r.get('parent_id') or 0),
                'title': r.get('title') or '',
                'alias': r.get('alias') or '',
                'path': r.get('path') or '',
                'level': int(r.get('level') or 0),
                'published': str(r.get('published')) == '1',
                'extension': r.get('extension') or '',
            }
        self._tables[key] = out
        return out

    def category_path(self, cid):
        """['snaryazhenie', 'eda'] — путь алиасов от корня (без ROOT)."""
        cats = self.categories()
        parts = []
        seen = set()
        cur = cats.get(int(cid))
        while cur and cur['id'] not in seen and cur['path'] != '':
            seen.add(cur['id'])
            parts.append(cur['alias'])
            cur = cats.get(cur['parent_id'])
        return list(reversed(parts))

    def articles(self, published_only=False):
        """Статьи com_content как словари (introtext/fulltext раскрыты)."""
        key = '_articles'
        if key not in self._tables:
            out = []
            for r in self.records('jos_content'):
                try:
                    aid = int(r['id'])
                    catid = int(r['catid'] or 0)
                except (TypeError, ValueError):
                    continue
                out.append({
                    'id': aid,
                    'catid': catid,
                    'title': r.get('title') or '',
                    'alias': r.get('alias') or '',
                    'introtext': r.get('introtext') or '',
                    'fulltext': r.get('fulltext') or '',
                    'state': int(r.get('state') or 0),
                    'access': r.get('access'),
                    'language': r.get('language') or '',
                })
            self._tables[key] = out
        rows = self._tables[key]
        return [a for a in rows if a['state'] == 1] if published_only else rows

    def menu(self):
        key = '_menu'
        if key not in self._tables:
            out = []
            for r in self.records('jos_menu'):
                out.append({
                    'id': int(r['id'] or 0),
                    'title': r.get('title') or '',
                    'alias': r.get('alias') or '',
                    'path': r.get('path') or '',
                    'link': r.get('link') or '',
                    'type': r.get('type') or '',
                    'published': str(r.get('published')) == '1',
                    'menutype': r.get('menutype') or '',
                    'parent_id': int(r.get('parent_id') or 0),
                })
            self._tables[key] = out
        return self._tables[key]

    def rereplacer(self):
        key = '_rr'
        if key not in self._tables:
            out = []
            for r in self.records('jos_rereplacer'):
                params = {}
                try:
                    params = json.loads(r.get('params') or '{}')
                except ValueError:
                    pass
                out.append({
                    'id': int(r['id'] or 0),
                    'name': r.get('name') or '',
                    'search': r.get('search') or '',
                    'replace': r.get('replace') or '',
                    'area': r.get('area') or '',
                    'published': str(r.get('published')) == '1',
                    'params': params,
                })
            self._tables[key] = out
        return self._tables[key]


# ------------------------------------------------------------------ токены ---
TOKEN_RE = re.compile(r'\{([^{}]{1,60})\}|«([^«»]{1,60})»|“([^“”]{1,60})”')
TAG_RE = re.compile(r'<[^>]+>')


def plain_text(html):
    """HTML -> текст без тегов (для проверки токенов в статьях)."""
    x = re.sub(r'<(script|style)\b.*?</\1>', ' ', html or '', flags=re.S | re.I)
    x = re.sub(r'<br\s*/?>|</p>|</div>|</li>|</tr>', '\n', x, flags=re.I)
    x = TAG_RE.sub(' ', x)
    x = x.replace('&nbsp;', ' ').replace('&laquo;', '«').replace('&raquo;', '»')
    x = x.replace('&quot;', '"').replace('&amp;', '&')
    return re.sub(r'[ \t]+', ' ', x)


def find_tokens(text):
    """Все {..}/«..»/“..” в тексте: [(вид, содержимое, позиция)]."""
    out = []
    for m in TOKEN_RE.finditer(text or ''):
        if m.group(1) is not None:
            kind = 'brace'
        elif m.group(2) is not None:
            kind = 'quote'
        else:
            kind = 'dquote'
        inner = next((g for g in m.groups() if g is not None), '')
        out.append((kind, inner.strip(), m.start()))
    return out


# --------------------------------------------------------------------- CLI ---
def _main(argv):
    import argparse
    ap = argparse.ArgumentParser(description='Чтение дампа старого сайта (Joomla).')
    ap.add_argument('--dump', help='путь к .sql/.sql.gz (по умолчанию в корне репозитория)')
    ap.add_argument('--stats', action='store_true', help='сколько таблиц/строк')
    ap.add_argument('--categories', action='store_true', help='дерево категорий')
    ap.add_argument('--articles', action='store_true', help='статьи (можно с --cat)')
    ap.add_argument('--cat', help='алиас категории или её id (для --articles)')
    ap.add_argument('--tokens', action='store_true', help='все токены в статьях')
    ap.add_argument('--limit', type=int, default=40)
    a = ap.parse_args(argv[1:])

    d = Dump(a.dump)

    if a.stats:
        for t in ('jos_categories', 'jos_content', 'jos_menu', 'jos_rereplacer'):
            print('%-16s %d строк' % (t, len(d.rows(t))))
        return 0

    if a.categories:
        for cid, c in sorted(d.categories().items()):
            print('%3d  %-28s %-32s /%s' % (cid, c['title'][:28], c['alias'][:32],
                                            '/'.join(d.category_path(cid))))
        return 0

    if a.tokens:
        seen = {}
        for art in d.articles():
            body = plain_text(art['introtext'] + ' ' + art['fulltext'])
            for kind, inner, _ in find_tokens(body):
                seen.setdefault((kind, inner), set()).add(art['title'])
        for (kind, inner), titles in sorted(seen.items(), key=lambda x: (x[0][0], x[0][1].lower())):
            print('%-6s %-40s %s' % (kind, inner, '; '.join(sorted(titles))[:70]))
        print('всего разных токенов: %d' % len(seen))
        return 0

    if a.articles:
        want = None
        if a.cat:
            if a.cat.isdigit():
                want = int(a.cat)
            else:
                for cid, c in d.categories().items():
                    if c['alias'] == a.cat:
                        want = cid
                        break
        n = 0
        for art in d.articles():
            if want is not None and art['catid'] != want:
                continue
            print('%5d  cat=%-3d %-24s %s' % (art['id'], art['catid'],
                                              art['alias'][:24], art['title'][:70]))
            n += 1
            if n >= a.limit:
                break
        print('показано %d' % n)
        return 0

    ap.print_help()
    return 1


if __name__ == '__main__':
    sys.exit(_main(sys.argv))
