# -*- coding: utf-8 -*-
"""
make_pages — создание материалов Joomla из данных companion-репозитория
(Fallout 2d20) в утверждённой вёрстке каталога.

Статья = статичный HTML (bootstrap-сетка) без <style> и <script>:
CSS/JS каталога лежат отдельно в assets/ и встраиваются в шаблон сайта.
Страницы НЕ привязаны к SP Page Builder (от SPPB отказались).
Публикация — через Joomla Web Services API (REST), не через SQL.
"""
__version__ = '0.1.0'
