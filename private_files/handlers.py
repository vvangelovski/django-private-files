import mimetypes
import os
from datetime import timedelta
from urllib.parse import parse_qs, quote, urlsplit

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.http import FileResponse, HttpResponse, HttpResponseNotModified, HttpResponseRedirect
from django.utils.http import http_date
from django.views.static import was_modified_since

from .compat import content_disposition_header


def basic(request, instance, field_name):
    field_file = getattr(instance, field_name)

    mimetype, encoding = mimetypes.guess_type(field_file.path)
    mimetype = mimetype or 'application/octet-stream'
    statobj = os.stat(field_file.path)
    if not was_modified_since(request.META.get('HTTP_IF_MODIFIED_SINCE'),
                              statobj.st_mtime):
        return HttpResponseNotModified(content_type=mimetype)
    basename = os.path.basename(field_file.path)
    field_file.open()
    with field_file as f:
        response = HttpResponse(f.read(), content_type=mimetype)
    response["Last-Modified"] = http_date(statobj.st_mtime)
    response["Content-Length"] = statobj.st_size
    if field_file.attachment:
        response['Content-Disposition'] = content_disposition_header(True, basename)
    if encoding:
        response["Content-Encoding"] = encoding
    return response


def x_accel_redirect(request, instance, field_name):
    field_file = getattr(instance, field_name)
    basename = os.path.basename(field_file.path)
    mimetype, encoding = mimetypes.guess_type(field_file.path)
    mimetype = mimetype or 'application/octet-stream'
    statobj = os.stat(field_file.path)
    response = HttpResponse()
    response['Content-Type'] = mimetype
    if field_file.attachment:
        response['Content-Disposition'] = content_disposition_header(True, basename)
    # Nginx URL-decodes this header.
    response["X-Accel-Redirect"] = quote("/%s" % field_file)
    response['Content-Length'] = statobj.st_size
    return response


def x_sendfile(request, instance, field_name):
    field_file = getattr(instance, field_name)
    basename = os.path.basename(field_file.path)
    mimetype, encoding = mimetypes.guess_type(field_file.path)
    mimetype = mimetype or 'application/octet-stream'
    statobj = os.stat(field_file.path)
    response = HttpResponse()
    response['Content-Type'] = mimetype
    if field_file.attachment:
        response['Content-Disposition'] = content_disposition_header(True, basename)
    # Header values are sent as Latin-1, this makes it the UTF-8 path. It is not URL-encoded, because
    # mod_xsendfile decodes it only since 1.0.
    response["X-Sendfile"] = field_file.path.encode('utf-8').decode('latin-1')
    response['Content-Length'] = statobj.st_size
    return response


def _content_disposition(field_file):
    return content_disposition_header(True, os.path.basename(field_file.name))


def _link_seconds():
    return getattr(settings, 'PRIVATE_DOWNLOAD_LINK_SECONDS', 60)


def _signed_redirect(instance, field_name, url, signatures):
    """Redirect to url, if its query has one of the signatures."""
    if not signatures & set(parse_qs(urlsplit(url).query)):
        # Such a link either does not work, or works for everyone and forever.
        raise ImproperlyConfigured('The storage of %s.%s returned a link that is not signed.'
                                   % (instance._meta.label, field_name))
    response = HttpResponseRedirect(url)
    response['Cache-Control'] = 'private, no-store'
    return response


def s3_redirect(request, instance, field_name):
    """Redirect to a short-lived link. For the S3 storage of django-storages."""
    field_file = getattr(instance, field_name)
    parameters = {}
    if field_file.attachment:
        parameters['ResponseContentDisposition'] = _content_disposition(field_file)
    url = field_file.storage.url(field_file.name, parameters=parameters, expire=_link_seconds())
    return _signed_redirect(instance, field_name, url, {'X-Amz-Signature', 'Signature'})


def gcs_redirect(request, instance, field_name):
    """Redirect to a short-lived link. For the Google Cloud storage of django-storages."""
    field_file = getattr(instance, field_name)
    parameters = {'expiration': timedelta(seconds=_link_seconds())}
    if field_file.attachment:
        parameters['response_disposition'] = _content_disposition(field_file)
    url = field_file.storage.url(field_file.name, parameters=parameters)
    return _signed_redirect(instance, field_name, url, {'X-Goog-Signature'})


def azure_redirect(request, instance, field_name):
    """Redirect to a short-lived link. For the Azure storage of django-storages."""
    field_file = getattr(instance, field_name)
    parameters = {}
    if field_file.attachment:
        parameters['content_disposition'] = _content_disposition(field_file)
    url = field_file.storage.url(field_file.name, parameters=parameters, expire=_link_seconds())
    return _signed_redirect(instance, field_name, url, {'sig'})


def stream(request, instance, field_name):
    """Send the file with Django, in parts. Works with every storage, also those without paths or links."""
    field_file = getattr(instance, field_name)
    mimetype, encoding = mimetypes.guess_type(field_file.name)
    size = field_file.size
    # Closes the file together with the response.
    response = FileResponse(field_file.storage.open(field_file.name))
    response['Content-Type'] = mimetype or 'application/octet-stream'
    response['Content-Length'] = size
    if encoding:
        response['Content-Encoding'] = encoding
    if field_file.attachment:
        response['Content-Disposition'] = _content_disposition(field_file)
    elif response.has_header('Content-Disposition'):
        # Newer Django versions add an "inline" one.
        del response['Content-Disposition']
    return response
