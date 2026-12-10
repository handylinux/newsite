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
        """Все материалы (постранично).

        В ответе API поле catid не отдаётся (None), поэтому фильтруем на сервере
        через filter[catid] — иначе постраничный обход отдаёт пустой список.
        """
        offset = 0
        flt = ('&filter[catid]=%d' % catid) if catid is not None else ''
        while True:
            q = '?page[limit]=%d&page[offset]=%d%s' % (limit, offset, flt)
            resp = self._req('GET', '/content/articles' + q)
            data = resp.get('data') or []
            for item in data:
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

    def create_category(self, title, alias, parent_id=1, published=1, description=''):
        """Категория com_content (POST /content/categories)."""
        attrs = {'title': title, 'alias': alias, 'parent_id': parent_id,
                 'published': published, 'description': description,
                 'language': '*', 'extension': 'com_content'}
        resp = self._req('POST', '/content/categories', attrs)
        return resp['data']['attributes']

    def ensure_category(self, title, alias, parent_alias=None, published=0):
        """Категория по alias; создаёт, если её нет. Возвращает (id, действие)."""
        found = self.find_category(alias)
        if found:
            return int(found['id']), 'exists'
        parent_id = 1
        if parent_alias:
            parent = self.find_category(parent_alias)
            if not parent:
                raise JoomlaAPIError(0, 'нет категории-родителя %r' % parent_alias)
            parent_id = int(parent['id'])
        attrs = self.create_category(title, alias, parent_id=parent_id, published=published)
        return int(attrs['id']), 'created'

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
    def _media_path(self, path):
        """media-адаптер сайта корнем считает /images: путь сайта
        '/images/weapons' в API = '/weapons'; '/images/x.png' -> '/x.png'."""
        p = path.rstrip('/')
        return p[len('/images'):] if p.startswith('/images') else p

    def upload_file(self, dest_dir, name, data):
        """Загрузка файла в media. dest_dir — путь САЙТА вида '/images/weapons'.
        Перезапись — PUT на полный путь файла в терминах адаптера.
        Маршруты webservices-media: /media/files, /media/directories."""
        import base64
        import urllib.parse
        b64 = base64.b64encode(data).decode('ascii')
        d = self._media_path(dest_dir)
        q = '?path=' + urllib.parse.quote(d or '/')
        try:
            self._req('POST', '/media/files' + q, {'name': name, 'content': b64})
            return 'created'
        except JoomlaAPIError as e:
            if e.status in (400, 409, 422):  # уже существует -> перезапись
                self._req('PUT', '/media/files?path=%s'
                          % urllib.parse.quote((d + '/' + name) if d else '/' + name),
                          {'name': name, 'content': b64})
                return 'updated'
            raise

    def ensure_dir(self, path):
        """Создаёт папку в media, если её нет (path — путь сайта)."""
        import urllib.parse
        p = self._media_path(path)
        parent, _, name = p.rstrip('/').rpartition('/')
        try:
            self._req('POST', '/media/directories?path=' +
                      urllib.parse.quote(parent or '/'),
                      {'name': name})
        except JoomlaAPIError as e:
            if e.status not in (400, 409, 422):
                raise

    def file_exists(self, full_path):
        """Есть ли файл/папка в media (full_path — путь сайта '/images/...')."""
        import urllib.parse
        p = self._media_path(full_path)
        parent, _, name = p.rstrip('/').rpartition('/')
        try:
            r = self._req('GET', '/media/files?path=' + urllib.parse.quote(parent or '/'))
            for it in (r.get('data') or []):
                if it.get('attributes', {}).get('name') == name:
                    return True
        except JoomlaAPIError:
            return False
        return False
