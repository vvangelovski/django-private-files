Web servers
===========

The ``PRIVATE_DOWNLOAD_HANDLER`` setting says who sends the file after Django has allowed it:

==============================================  ============================================
``PRIVATE_DOWNLOAD_HANDLER``                    Sent by
==============================================  ============================================
``'private_files.handlers.basic'`` (default)    Django
``'private_files.handlers.x_accel_redirect'``   Nginx
``'private_files.handlers.x_sendfile'``         Apache with mod_xsendfile, or lighttpd
``'private_files.handlers.s3_redirect'``        Amazon S3, see :doc:`s3`
==============================================  ============================================

The basic handler needs no configuration. It reads the whole file into memory and keeps a Django process busy, so use
one of the others for large files or busy sites.

.. warning::

    With every handler, also the basic one, make sure that the web server does not serve the private files by
    itself. If ``/media/`` is public and your files are in ``media/reports/``, anyone can open
    ``/media/reports/name.pdf`` without Django being asked. The examples below block this.

The examples assume:

- ``MEDIA_ROOT`` is ``/srv/example/media/`` and ``MEDIA_URL`` is ``/media/``
- private files have ``upload_to='reports'``
- everything else in ``MEDIA_ROOT`` is public

Nginx
-----

.. code-block:: python

    PRIVATE_DOWNLOAD_HANDLER = 'private_files.handlers.x_accel_redirect'

Django answers with a header such as ``X-Accel-Redirect: /reports/name.pdf``: a slash and the name of the file in its
storage. Add an ``internal`` location for each private folder. Nginx uses it only for these answers, not for requests
from outside:

.. code-block:: nginx

    server {
        listen 80;
        server_name example.com;

        # Private files, only after Django allowed it.
        location /reports/ {
            internal;
            root /srv/example/media;
        }

        # Public files.
        location /media/ {
            alias /srv/example/media/;
        }

        # Private files are not available here.
        location /media/reports/ {
            deny all;
        }

        location / {
            proxy_pass http://127.0.0.1:8000;
            proxy_set_header Host $host;
        }
    }

If your site has pages under ``/reports/``, choose another ``upload_to``, because the internal location hides them.

Nginx has to be 1.5.9 or newer. Older versions do not decode the header, so names with spaces or accents fail.

Apache
------

.. code-block:: python

    PRIVATE_DOWNLOAD_HANDLER = 'private_files.handlers.x_sendfile'

This needs `mod_xsendfile <https://github.com/nmaier/mod_xsendfile>`_. Django answers with the full path of the file in
the ``X-Sendfile`` header. ``XSendFilePath`` allows the module to send files from that folder:

.. code-block:: apacheconf

    <VirtualHost *:80>
        ServerName example.com

        XSendFile On
        XSendFilePath /srv/example/media/reports

        # Public files.
        Alias /media/ /srv/example/media/
        <Directory /srv/example/media>
            Require all granted
        </Directory>

        # Private files are not available here.
        <Directory /srv/example/media/reports>
            Require all denied
        </Directory>

        WSGIDaemonProcess example python-home=/srv/example/venv python-path=/srv/example/project
        WSGIProcessGroup example
        WSGIScriptAlias / /srv/example/project/example/wsgi.py
        <Directory /srv/example/project/example>
            Require all granted
        </Directory>
    </VirtualHost>

lighttpd
--------

lighttpd understands the same header, so use the ``x_sendfile`` handler. Turn on ``x-sendfile`` and set
``x-sendfile-docroot`` for your backend, and deny access to the private folder. This has not been tested.

Checking your setup
-------------------

After every change to the server, try these for a private file while logged out:

1. The link from ``.url`` gives "403 Forbidden".
2. The direct address, such as ``/media/reports/name.pdf``, gives 403 or 404.

Then open the link from ``.url`` as a user who may have the file.

=====================================  ====================================================================
What you see                           Likely reason
=====================================  ====================================================================
The download is empty                  The web server did not act on the header. Check that the handler
                                       matches the server and that the module is on.
404 from Nginx for an allowed file     No ``internal`` location matches the folder, or its ``root`` is wrong.
A direct address opens the file        The rule that blocks the private folder is missing.
Single-use links fail at random        The cache is not shared between processes, see :doc:`usage`.
=====================================  ====================================================================
