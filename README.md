# django-private-files

[![Tests](https://github.com/vvangelovski/django-private-files/actions/workflows/tests.yml/badge.svg)](https://github.com/vvangelovski/django-private-files/actions/workflows/tests.yml)

Decide in Django who may download an uploaded file, and let your web server send it.

You replace `FileField` with `PrivateFileField` and give it a function that says yes or no. The link to the file
then goes through Django, which checks the rule first. Django can send the file itself, or leave that to Nginx
or Caddy (`X-Accel-Redirect`), Apache or lighttpd (`X-Sendfile`), or Amazon S3.

Works with Django 1.11 to 6.1 on Python 3.7 to 3.15.

## Quick start

```bash
pip install django-private-files
```

Add the app and its URLs:

```python
# settings.py
INSTALLED_APPS = [
    # ...
    'private_files',
]
```

```python
# urls.py
from django.urls import include, path

urlpatterns = [
    # ...
    path('private_files/', include('private_files.urls')),
]
```

Use the field:

```python
from django.db import models
from private_files import PrivateFileField


def is_owner(request, instance):
    return request.user.is_authenticated and instance.owner_id == request.user.pk


class Invoice(models.Model):
    owner = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    document = PrivateFileField(upload_to='invoices', condition=is_owner)
```

Link to it as usual, with `{{ invoice.document.url }}`. The owner gets the file, everyone else gets a
"403 Forbidden" page. Without `condition`, every logged-in user may open the file.

**Important:** this protects the links that Django creates. If your web server also serves the upload folder
directly, for example under `/media/`, the files are still public there. See
[Web servers](https://django-private-files.readthedocs.io/en/latest/serverconf.html) for how to block that.

## Documentation

- [Installation](https://django-private-files.readthedocs.io/en/latest/installation.html)
- [Usage](https://django-private-files.readthedocs.io/en/latest/usage.html): rules, single-use links, counting downloads
- [Amazon S3](https://django-private-files.readthedocs.io/en/latest/s3.html)
- [Web servers](https://django-private-files.readthedocs.io/en/latest/serverconf.html): Nginx, Apache, lighttpd and Caddy
- [Changelog](CHANGELOG.md), with notes on upgrading from 1.0.1

## Development

The tests need only Django:

```bash
python runtests.py
```

The integration tests download files through real web servers and from a local S3 emulator. They are made for Debian
and Ubuntu, and need [Caddy](https://caddyserver.com/docs/install) 2.7 or newer:

```bash
sudo apt-get install nginx apache2 libapache2-mod-xsendfile lighttpd
python runtests.py private_files.tests.integration.servers

pip install "django-storages[s3]" "moto[s3,server]"
python runtests.py private_files.tests.integration.s3
```

## License

BSD, see [LICENSE.txt](LICENSE.txt).
