Cloud storage
=============

Files can also be in a cloud storage, through `django-storages <https://django-storages.readthedocs.io/>`_. There are
two ways to send them:

- **Redirect:** Django checks the condition and redirects the browser to a signed link, which the cloud accepts only for
  a short time. This is fast, and Django does not handle the file.
- **Stream:** Django checks the condition, reads the file from the storage and sends it. This is slower, but no link to
  the file ever leaves your server.

==============================================  =============================================
``PRIVATE_DOWNLOAD_HANDLER``                    For
==============================================  =============================================
``'private_files.handlers.s3_redirect'``        Amazon S3 and services with the same interface
``'private_files.handlers.gcs_redirect'``       Google Cloud Storage
``'private_files.handlers.azure_redirect'``     Azure Blob Storage
``'private_files.handlers.stream'``             Every storage
==============================================  =============================================

The setting is for the whole project. If your private files are in different kinds of storage, use ``stream``, or
:ref:`write your own handler <own-handler>` that chooses.

.. warning::

    Block public access to the bucket or container. Otherwise anyone who knows a file's address can open it without
    Django being asked.

The examples below use the ``STORAGES`` setting of Django 4.2 and newer. They leave out ``'staticfiles'``, which has to
stay in the setting.

How signed links work
---------------------

A signed link works for 60 seconds. To change that:

.. code-block:: python

    PRIVATE_DOWNLOAD_LINK_SECONDS = 30

Only the start of the download has to be within that time.

**Until it expires, a signed link works for everyone who has it**, also if the user passes it on or logs out. This is
the same with ``single_use=True``: the link from Django works once, but the signed link it leads to works until it
expires. So keep the time short, and use ``stream`` if that is not acceptable.

The links that you show on your pages, from ``.url``, still go to Django. They do not expire, and the condition is
checked each time.

Amazon S3
---------

.. code-block:: bash

    pip install "django-storages[s3]"

.. code-block:: python

    PRIVATE_DOWNLOAD_HANDLER = 'private_files.handlers.s3_redirect'

    STORAGES = {
        'default': {
            'BACKEND': 'storages.backends.s3.S3Storage',
            'OPTIONS': {
                'bucket_name': 'example-private',
                'region_name': 'eu-west-1',
            },
        },
    }

With ``custom_domain``, you also need a CloudFront key, so that the storage can sign the links. ``attachment`` has no
effect then.

Services like Amazon S3
~~~~~~~~~~~~~~~~~~~~~~~

Many services have the same interface as Amazon S3. Use the same handler and add the service's ``endpoint_url``. For
example, for Oracle Cloud, with a "Customer Secret Key":

.. code-block:: python

    'OPTIONS': {
        'bucket_name': 'example-private',
        'region_name': 'eu-frankfurt-1',
        'endpoint_url': 'https://NAMESPACE.compat.objectstorage.eu-frankfurt-1.oraclecloud.com',
        'addressing_style': 'path',
        'access_key': '...',
        'secret_key': '...',
    },

This should work the same way for Cloudflare R2, DigitalOcean Spaces, Backblaze B2, Wasabi and MinIO. We test with
Versity Gateway, an S3 server that checks the signatures, but not with each of these services.

Google Cloud Storage
--------------------

.. code-block:: bash

    pip install "django-storages[google]"

.. code-block:: python

    PRIVATE_DOWNLOAD_HANDLER = 'private_files.handlers.gcs_redirect'

    STORAGES = {
        'default': {
            'BACKEND': 'storages.backends.gcloud.GoogleCloudStorage',
            'OPTIONS': {
                'bucket_name': 'example-private',
            },
        },
    }

Signing needs the private key of a service account. If your site runs on Google Cloud without a key file, set
``'iam_sign_blob': True``, and allow the service account to sign (the role "Service Account Token Creator").

Azure Blob Storage
------------------

.. code-block:: bash

    pip install "django-storages[azure]"

.. code-block:: python

    PRIVATE_DOWNLOAD_HANDLER = 'private_files.handlers.azure_redirect'

    STORAGES = {
        'default': {
            'BACKEND': 'storages.backends.azure_storage.AzureStorage',
            'OPTIONS': {
                'account_name': 'example',
                'account_key': '...',
                'azure_container': 'private',
            },
        },
    }

Signing needs the ``account_key`` or a ``token_credential``. An ``sas_token`` is not enough.

Other storages
--------------

``stream`` works with every storage that can open files, such as Dropbox, SFTP or your own:

.. code-block:: python

    PRIVATE_DOWNLOAD_HANDLER = 'private_files.handlers.stream'

It keeps a Django process busy until the download is finished. Many storages also fetch the whole file before the first
part is sent, so large files start slowly. Browsers cannot continue an interrupted download.

``stream`` is also useful for files on a local disk, because unlike the basic handler it does not read the whole file
into memory. It does not answer ``If-Modified-Since``.

"The storage returned a link that is not signed"
------------------------------------------------

The redirecting handlers stop with this error rather than send users to an address without protection. Check that:

- the handler matches the storage
- ``querystring_auth`` is on for Amazon and Google, which is the default
- ``default_acl`` is not ``'publicRead'`` for Google
- there is a CloudFront key if you use ``custom_domain`` with Amazon
