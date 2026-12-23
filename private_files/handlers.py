import mimetypes
import os
from urllib.parse import parse_qs, quote, urlsplit

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpResponse, HttpResponseNotModified, HttpResponseRedirect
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


def s3_redirect(request, instance, field_name):
    """Redirect to a short-lived link. For the S3 storage of django-storages."""
    field_file = getattr(instance, field_name)
    parameters = {}
    if field_file.attachment:
        parameters['ResponseContentDisposition'] = content_disposition_header(True, os.path.basename(field_file.name))
    url = field_file.storage.url(field_file.name, parameters=parameters,
                                 expire=getattr(settings, 'PRIVATE_DOWNLOAD_LINK_SECONDS', 60))
    if not {'X-Amz-Signature', 'Signature'} & set(parse_qs(urlsplit(url).query)):
        # Such a link either does not work, or works for everyone and forever.
        raise ImproperlyConfigured('The storage of %s.%s returned a link that is not signed.'
                                   % (instance._meta.label, field_name))
    response = HttpResponseRedirect(url)
    response['Cache-Control'] = 'private, no-store'
    return response
