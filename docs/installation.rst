Installation
============

Install the package:

.. code-block:: bash

    pip install django-private-files

Add it to ``INSTALLED_APPS``:

.. code-block:: python

    INSTALLED_APPS = [
        # ...
        'private_files',
    ]

Include its URLs. Do not give them a namespace, because the field looks up the URL by its plain name:

.. code-block:: python

    from django.urls import include, path

    urlpatterns = [
        # ...
        path('private_files/', include('private_files.urls')),
    ]

On Django 1.11, write ``url(r'^private_files/', include('private_files.urls'))`` with ``url`` and ``include`` from
``django.conf.urls``.

The conditions usually look at ``request.user``, so the session and authentication middleware have to be on. They
are in a new Django project.

The app has no tables of its own. You can go on to :doc:`usage`, and before going live to :doc:`serverconf`.

Changing an existing ``FileField``
----------------------------------

Replace ``FileField`` with ``PrivateFileField`` and run ``makemigrations``. The database column stays the same and
the files stay where they are. Links that people saved before still point to the old address, so block that address in
your web server.

Requirements
------------

The files have to be on a disk that Django can read, or in a storage of django-storages, such as
Amazon S3, Google Cloud Storage or Azure, see :doc:`clouds`.
