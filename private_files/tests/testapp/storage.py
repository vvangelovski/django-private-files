from io import BytesIO
from urllib.parse import quote, urlencode

from django.core.files.base import File
from django.core.files.storage import Storage


class RemoteStorage(Storage):
    """Like the cloud storages in django-storages: it has no path(), and url() takes extra options.

    The options end up in the query, so that tests can see them.
    """
    signature = 'Signature'
    content = b'private content'

    def _save(self, name, content):
        return name

    def _open(self, name, mode='rb'):
        self.opened = File(BytesIO(self.content), name)
        return self.opened

    def exists(self, name):
        return False

    def size(self, name):
        return len(self.content)

    def url(self, name, parameters=None, **options):
        url = 'https://bucket.example.com/%s' % quote(name)
        if not self.signature:
            return url
        return '%s?%s' % (url, urlencode(dict(parameters or {}, **dict(options, **{self.signature: 'abc'}))))
