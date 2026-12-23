django-private-files
====================

Decide in Django who may download an uploaded file, and let your web server send it.

``PrivateFileField`` is a ``FileField`` with a rule. A request for the file goes like this:

1. The browser opens the link from ``instance.document.url``, which leads to a Django view.
2. The view looks up the object and calls the field's ``condition`` with the request and the object.
3. If the condition says no, the answer is "403 Forbidden".
4. If it says yes, the ``pre_download`` signal is sent, and the *handler* from your settings sends the file. The
   handler is either Django itself, an instruction to Nginx, Caddy, Apache or lighttpd to do it, or a redirect to a
   cloud storage.

It works with Django 1.11 to 6.1 on Python 3.7 to 3.15.

.. toctree::
    :maxdepth: 2

    installation
    usage
    serverconf
    clouds
