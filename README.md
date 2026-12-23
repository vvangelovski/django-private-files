# django-private-files

[![Tests](https://github.com/vvangelovski/django-private-files/actions/workflows/tests.yml/badge.svg)](https://github.com/vvangelovski/django-private-files/actions/workflows/tests.yml)

Decide in Django who may download an uploaded file, and let your web server send it.

You replace `FileField` with `PrivateFileField` and give it a function that says yes or no. The link to the file
then goes through Django, which checks the rule first. Django can send the file itself, or leave that to Nginx
or Caddy (`X-Accel-Redirect`), Apache or lighttpd (`X-Sendfile`), or a cloud storage: Amazon S3,
Google Cloud Storage or Azure.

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
- [Cloud storage](https://django-private-files.readthedocs.io/en/latest/clouds.html): Amazon S3, Google, Azure and others
- [Web servers](https://django-private-files.readthedocs.io/en/latest/serverconf.html): Nginx, Apache, lighttpd and Caddy
- [Changelog](CHANGELOG.md), with notes on upgrading from 1.0.1

## Development

The tests need only Django:

```bash
python runtests.py
```

The integration tests download files through real web servers and from local servers that behave like
cloud storages. They are made for Debian
and Ubuntu, and need [Caddy](https://caddyserver.com/docs/install) 2.7 or newer:

```bash
sudo apt-get install nginx apache2 libapache2-mod-xsendfile lighttpd
python runtests.py private_files.tests.integration.servers

pip install "django-storages[s3,google,azure]" "moto[s3,server]"
docker run -d -p 7070:7070 -v s3-files:/data -e ROOT_ACCESS_KEY=testkey -e ROOT_SECRET_KEY=testsecret \
    versity/versitygw:v1.12.0 posix /data
docker run -d -p 10000:10000 mcr.microsoft.com/azure-storage/azurite \
    azurite-blob --blobHost 0.0.0.0 --skipApiVersionCheck
docker run -d -p 4443:4443 fsouza/fake-gcs-server:1.56.1 -scheme http -public-host 127.0.0.1:4443
python runtests.py private_files.tests.integration.clouds
```

## License

BSD, see [LICENSE.txt](LICENSE.txt).
