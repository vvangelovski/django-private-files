Installation
==============

Install from PyPI with ``pip``:

.. code-block:: bash

    pip install django-private-files

or, if you want to hack on the code, install a checkout in editable mode:

.. code-block:: bash

    pip install -e .

In your settings.py ``INSTALLED_APPS`` add ``private_files``.

In your urls.py add the ``private_files`` application urls:

.. code-block:: python

    from django.contrib import admin
    from django.urls import include, path

    urlpatterns = [
        path('private_files/', include('private_files.urls')),
        path('admin/', admin.site.urls),
    ]
