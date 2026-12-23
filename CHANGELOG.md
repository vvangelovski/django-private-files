# Changelog

## 2.0.0 (unreleased)

The rules for who may open a file are the same as in 1.0.1. Models, migrations and settings need no changes.

### Changed

- Supports Django 4.2, 5.2, 6.0 and 6.1, on Python 3.10 to 3.15. For older versions, stay on 1.0.1.
- `six` is no longer needed.
- `private_files.__version__` is a string now. `VERSION`, `NAME`, `get_version()` and `get_git_changeset()` are gone.
- `If-Modified-Since` only compares dates. The old, non-standard `length` part is ignored, as in Django itself.

### Fixed

- File names with spaces, quotes or accents are correct when downloaded (`Content-Disposition`).
- The Nginx and `X-Sendfile` handlers find files with accents and other non-ASCII characters in their path.
  The Nginx handler also finds files with `%` or `?` in their path. This needs Nginx 1.5.9 or later.
- The basic handler closes the file also when reading it fails.

### Upgrading

In your own `condition` functions, replace `request.user.is_anonymous()` with `request.user.is_anonymous`. Django
removed the method form in 2.0.

## 1.0.1 (2018-03-20)

- Last release for Django 1.x and 2.0, and for Python 2.7.
