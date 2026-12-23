"""Fallbacks for older Django versions."""
from urllib.parse import quote

try:
    from django.urls import re_path
except ImportError:  # Django < 2.0
    from django.conf.urls import url as re_path

try:
    from django.utils.http import content_disposition_header
except ImportError:  # Django < 4.2
    def content_disposition_header(as_attachment, filename):
        disposition = 'attachment' if as_attachment else 'inline'
        try:
            filename.encode('ascii')
            file_expr = 'filename="{}"'.format(filename.replace('\\', '\\\\').replace('"', r'\"'))
        except UnicodeEncodeError:
            file_expr = "filename*=utf-8''{}".format(quote(filename))
        return '{}; {}'.format(disposition, file_expr)

__all__ = ['content_disposition_header', 're_path']
