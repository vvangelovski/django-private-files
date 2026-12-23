# Changelog

## 2.0.0 (unreleased)

The rules for who may open a file are the same as in 1.0.1. Models, migrations and settings need no changes.

### Added

- The `private_files.handlers.s3_redirect` handler, for files in Amazon S3 or compatible services through
  django-storages. It is only used if you choose it.
- Tested configurations for Nginx, Apache, lighttpd and Caddy.

### Changed

- Supports Django 1.11 to 6.1 on Python 3.7 to 3.15. For Python 2.7 or Django 1.10 and older, stay on 1.0.1.
- `six` is no longer needed.
- `private_files.__version__` is a string now. `VERSION`, `NAME`, `get_version()` and `get_git_changeset()` are gone.
- `If-Modified-Since` only compares dates. The old, non-standard `length` part is no longer checked.
- The documentation is rewritten, with current server examples.

### Fixed

- File names with spaces, quotes or accents are correct when downloaded (`Content-Disposition`).
- The Nginx and `X-Sendfile` handlers find files with accents and other non-ASCII characters in their path.
  The Nginx handler also finds files with `%` or `?` in their path. This needs Nginx 1.5.9 or later.
- The basic handler closes the file also when reading it fails.

### Upgrading

You can install 2.0.0 while still on Django 1.11 and upgrade Django afterwards.

In your own `condition` functions, replace `request.user.is_anonymous()` with `request.user.is_anonymous`, which works
from Django 1.10. Django removed the method form in 2.0.

## 1.0.1 (2018-03-20)

- Last release for Python 2.7 and for Django 1.10 and older.
