# django-private-files

[![Tests](https://github.com/vvangelovski/django-private-files/actions/workflows/tests.yml/badge.svg)](https://github.com/vvangelovski/django-private-files/actions/workflows/tests.yml)

This application provides utilities for controlling access to static files based on
conditions you can specify within your Django application.
It provides a ``PrivateFileField`` model field and appropriate signals for monitoring access to static content.
The basic goal is that you should be able to specify permissions for each ``PrivateFileField`` instance in
one method (or callable) and leave the rest to django-private-files.
Additionally you should be able to switch server (eg. from nginx to lighttpd) without hassle and remove
this application from your project without changes to your database.


It supports the following methods for limiting access to files:

* Basic - files are served with Python (not recommended for production if you have another choice)
* Nginx (X-Accel-Redirect) - you can specify protected locations within your nginx configuration file
* xsendfile - Apache (with mod_xsendfile), lighttpd and cherokee (not tested yet)


The test suite runs with Django 4.2, 5.2, 6.0 and 6.1 on Python 3.10 to 3.15. For older versions, use
release 1.0.1. The package has been used with Apache and Nginx. Cherokee and lighttpd use the same mechanism
as Apache mod_xsendfile, so it should work, but it's not been tested or documented.

The full documentation for the project can be found on [Read the Docs](https://django-private-files.readthedocs.io/).
Changes are listed in the [changelog](CHANGELOG.md).

To run the tests, install Django and run `python runtests.py`.
