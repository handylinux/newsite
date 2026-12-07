# -*- coding: utf-8 -*-
"""
joomla_api.py — клиент Joomla Web Services API (REST, Joomla 4/5).

Страницы создаются КАК МАТЕРИАЛЫ com_content (articletext = наш статичный
HTML) — БЕЗ SP Page Builder. Идемпотентно: материал ищется по alias+catid,
существующий — обновляется.

Требования на сайте:
  - плагины «Web Services - Content» и «Joomla API Authentication» включены;
  - у пользователя в профиле (вкладка «API Tokens») создан токен;
  - Web Services -> CORS при необходимости настроен.

Секреты — только через переменные окружения:
  JOOMLA_SITE  — адрес сайта, например https://fallout2d20.na4u.ru
  JOOMLA_TOKEN — API-токен пользователя (X-Joomla-Token)
"""
import json
import urllib.error
import urllib.request


class JoomlaAPIError(RuntimeError):
    def __init__(self, status, body):
        super().__init__('Joomla API %s: %s' % (status, body[:300]))
        self.status = status
        self.body = body


class JoomlaAPI:
    def __init__(self, site, token):
        self.base = site.rstrip('/') + '/api/index.php/v1'
        self.token = token

    def _req(self, method, path, payload=None):
        data = json.dumps(payload).encode('utf-8') if payload is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header('X-Joomla-Token', self.token)
        req.add_header('Accept', 'application/vnd.api+json')
        if data:
            req.add_header('Content-Type', 'application/json')
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            raise JoomlaAPIError(e.code, e.read().decode('utf-8', 'replace'))

    # ------------------------------------------------------------- статьи ---
    def iter_articles(self, catid=None, limit=100):
        """Все материалы (постранично); фильтр по категории — на клиенте,
        чтобы не зависеть от версии имени filter-параметра."""
        offset = 0
        while True:
            q = '?page[limit]=%d&page[offset]=%d' % (limit, offset)
            resp = self._req('GET', '/content/articles' + q)
            data = resp.get('data') or []
            for item in data:
                a = item.get('attributes', {})
                if catid is None or a.get('catid') == catid:
                    yield item
            links = resp.get('links') or {}
            nxt = links.get('next')
            if len(data) < limit or not nxt:
                return
            offset += limit

    def find_category(self, alias):
        """Категория com_content по alias (для push: id на целевом сайте)."""
        offset = 0
        while True:
            resp = self._req('GET', '/content/categories?page[limit]=100&page[offset]=%d' % offset)
            data = resp.get('data') or []
            for item in data:
                a = item.get('attributes', {})
                if a.get('alias') == alias and a.get('published', 1) != -2:
                    return a
            if len(data) < 100:
                return None
            offset += 100

    def find_article(self, catid, alias):
        for item in self.iter_articles(catid):
            if item['attributes'].get('alias') == alias:
                return item['attributes']
        return None

    def create_article(self, attrs):
        resp = self._req('POST', '/content/articles', attrs)
        return resp['data']['attributes']

    def update_article(self, art_id, attrs):
        # PUT /content/articles/{id} на этом сайте (Joomla 5) даёт 404 —
        # частичное обновление через PATCH работает штатно
        resp = self._req('PATCH', '/content/articles/%d' % art_id, attrs)
        return resp['data']['attributes']

    def upsert_article(self, title, alias, articletext, catid, state=1, language='*'):
        attrs = {'title': title, 'alias': alias, 'articletext': articletext,
                 'catid': catid, 'state': state, 'language': language}
        existing = self.find_article(catid, alias)
        if existing:
            updated = self.update_article(existing['id'], attrs)
            return ('updated', updated['id'])
        created = self.create_article(attrs)
        return ('created', created['id'])

    # ------------------------------------------------------------- media ----
    def upload_file(self, dest_dir, name, data):
        """Загрузка файла в media. dest_dir вида '/images/weapons'.
        data — bytes; для overwrite используется PUT на тот же путь."""
        import base64
        import urllib.parse
        b64 = base64.b64encode(data).decode('ascii')
        q = '?path=' + urllib.parse.quote(dest_dir)
        try:
            self._req('POST', '/content/media/files' + q,
                      {'name': name, 'content': b64})
            return 'created'
        except JoomlaAPIError as e:
            if e.status in (400, 409, 422):  # уже существует -> перезапись
                self._req('PUT', '/content/media/files%s&name=%s'
                          % (q, urllib.parse.quote(name)),
                          {'name': name, 'content': b64})
                return 'updated'
            raise

    def ensure_dir(self, path):
        """Создаёт папку в media, если её нет (parent уже существует)."""
        import urllib.parse
        parent, _, name = path.rstrip('/').rpartition('/')
        try:
            self._req('POST', '/content/media/directories?path=' +
                      urllib.parse.quote(parent or '/'),
                      {'name': name, 'path': parent or '/'})
        except JoomlaAPIError as e:
            if e.status not in (400, 409, 422):
                raise
