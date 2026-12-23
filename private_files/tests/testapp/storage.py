from urllib.parse import quote, urlencode

from django.core.files.storage import Storage


class RemoteStorage(Storage):
    """Has the interface of the S3 storage in django-storages. Like that one, it has no path()."""
    signed = True

    def _save(self, name, content):
        return name

    def exists(self, name):
        return False

    def url(self, name, parameters=None, expire=3600, http_method=None):
        url = 'https://bucket.example.com/%s' % quote(name)
        if not self.signed:
            return url
        return '%s?%s' % (url, urlencode(dict(parameters or {}, Expires=expire, Signature='abc')))
