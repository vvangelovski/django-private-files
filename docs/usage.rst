Usage
=====

The field
---------

.. code-block:: python

    from django.db import models
    from private_files import PrivateFileField

    class Report(models.Model):
        document = PrivateFileField(upload_to='reports')

``PrivateFileField`` takes everything that ``FileField`` takes, and three more options:

``condition``
    A function that decides who may open the file. By default, every logged-in user may.

``attachment``
    ``True`` by default: the browser offers to save the file. With ``False`` it may show the file, for example an
    image or a PDF.

``single_use``
    ``False`` by default. With ``True``, every link works only once. See `Single-use links`_.

These options are not part of migrations. Changing them needs no new migration.

Get the link from ``report.document.url``, or ``{{ report.document.url }}`` in a template.

Deciding who may open a file
----------------------------

A condition gets the request and the object that has the file. It returns ``True`` to allow the download:

.. code-block:: python

    def is_owner_or_staff(request, instance):
        if not request.user.is_authenticated:
            return False
        return request.user.is_staff or instance.owner_id == request.user.pk

    class Report(models.Model):
        owner = models.ForeignKey('auth.User', on_delete=models.CASCADE)
        document = PrivateFileField(upload_to='reports', condition=is_owner_or_staff)

Check ``is_authenticated`` first. The ``pk`` of an anonymous user is ``None``, which would match an object without an
owner. The condition runs on every
request, also when the browser only asks whether its copy is still current.

Anyone may request any object's link, so the condition has to be right for every object, not only for those you link to.

Single-use links
----------------

With ``single_use=True``, each time you read ``.url`` you get a new link with its own key:

.. code-block:: python

    class Ticket(models.Model):
        pdf = PrivateFileField(upload_to='tickets', single_use=True)

- A link works once, within one hour.
- The condition still applies. A link does not let anyone in whom the condition refuses, and the refused request uses
  the link up.
- The keys are in Django's default cache. If you run more than one process, that cache has to be shared, such as Redis,
  Memcached or the database. Django's default, local memory, is separate for each process, so links would fail at random.

Knowing about downloads
-----------------------

The ``pre_download`` signal is sent when a request is allowed, right before the file is sent. It has ``instance``,
``field_name`` and ``request``. This counts downloads:

.. code-block:: python

    from django.db.models import F
    from django.dispatch import receiver
    from private_files import pre_download

    @receiver(pre_download, sender=Report)
    def count_download(sender, instance, field_name, request, **kwargs):
        Report.objects.filter(pk=instance.pk).update(downloads=F('downloads') + 1)

It is also sent when the browser asks whether its copy is still current and gets "304 Not Modified". It does not tell
you whether the download was completed.

.. _own-handler:

Writing your own handler
------------------------

``PRIVATE_DOWNLOAD_HANDLER`` is the dotted path of a function that returns the response. It is called only after the
condition said yes:

.. code-block:: python

    # settings.py
    PRIVATE_DOWNLOAD_HANDLER = 'myproject.downloads.uncached'

.. code-block:: python

    # myproject/downloads.py
    from private_files.handlers import basic

    def uncached(request, instance, field_name):
        response = basic(request, instance, field_name)
        response['Cache-Control'] = 'no-store'
        return response

The handlers that come with the package are described in :doc:`serverconf` and
:doc:`clouds`.
