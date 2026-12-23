import os
from unittest import mock

from django.core.files.base import File
from django.test import override_settings
from django.utils.http import http_date

from private_files.tests.base import PrivateFilesTestCase


class HandlerTestCase(PrivateFilesTestCase):

    def setUp(self):
        super().setUp()
        self.log_in(self.owner)

    def download(self, field_name='default', **extra):
        response = self.client.get(getattr(self.document, field_name).url, **extra)
        self.addCleanup(response.close)
        self.assertEqual(response.status_code, 200)
        return response


class CommonTests:
    """What every handler has to do."""

    def test_content_type(self):
        self.assertEqual(self.download()['Content-Type'], 'text/plain')

    def test_unknown_content_type(self):
        self.store_as('default', 'report.unknown-type')
        self.assertEqual(self.download()['Content-Type'], 'application/octet-stream')

    def test_content_length(self):
        self.assertEqual(self.download()['Content-Length'], str(len(self.content)))

    def test_attachment(self):
        self.assertTrue(self.download()['Content-Disposition'].startswith('attachment; filename='))

    def test_attachment_file_names(self):
        for name, expected in [
            ('report.txt', 'filename="report.txt"'),
            ('annual report.txt', 'filename="annual report.txt"'),
            ('a;b,c.txt', 'filename="a;b,c.txt"'),
            ('the "final" one.txt', r'filename="the \"final\" one.txt"'),
            ('r\u00e9sum\u00e9.txt', "filename*=utf-8''r%C3%A9sum%C3%A9.txt"),
            ('\u043e\u0442\u0447\u0435\u0442 1.txt',
             "filename*=utf-8''%D0%BE%D1%82%D1%87%D0%B5%D1%82%201.txt"),
        ]:
            with self.subTest(name=name):
                self.store_as('default', name)
                self.assertEqual(self.download()['Content-Disposition'], 'attachment; ' + expected)

    def test_not_an_attachment(self):
        self.assertFalse(self.download('inline').has_header('Content-Disposition'))


class BasicTests(CommonTests, HandlerTestCase):
    # No PRIVATE_DOWNLOAD_HANDLER setting: this handler is the default.

    def test_content(self):
        self.assertEqual(self.download().content, self.content)

    def test_content_encoding(self):
        self.store_as('default', 'report.txt.gz')
        self.assertEqual(self.download()['Content-Encoding'], 'gzip')

    def test_file_is_closed(self):
        opened = self.record_opened_files()
        self.download()
        self.assertEqual([f.closed for f in opened], [True])

    def test_file_is_closed_when_reading_fails(self):
        opened = self.record_opened_files()
        with mock.patch.object(File, 'read', side_effect=OSError, create=True):
            with self.assertRaises(OSError):
                self.client.get(self.document.default.url)
        self.assertEqual([f.closed for f in opened], [True])

    def record_opened_files(self):
        opened = []
        storage = self.document.default.storage
        real_open = storage.open

        def recording_open(*args, **kwargs):
            opened.append(real_open(*args, **kwargs))
            return opened[-1]

        patcher = mock.patch.object(storage, 'open', recording_open)
        patcher.start()
        self.addCleanup(patcher.stop)
        return opened


class IfModifiedSinceTests(HandlerTestCase):
    modified = 1500000000

    def setUp(self):
        super().setUp()
        os.utime(self.document.default.path, (self.modified, self.modified))

    def get(self, since):
        return self.client.get(self.document.default.url, HTTP_IF_MODIFIED_SINCE=since)

    def test_last_modified(self):
        self.assertEqual(self.download()['Last-Modified'], http_date(self.modified))

    def test_not_modified(self):
        response = self.get(http_date(self.modified))
        self.assertEqual(response.status_code, 304)
        self.assertEqual(response.content, b'')

    def test_modified(self):
        response = self.get(http_date(self.modified - 1))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, self.content)

    def test_invalid_date(self):
        self.assertEqual(self.get('not a date').status_code, 200)


@override_settings(PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.x_accel_redirect')
class XAccelRedirectTests(CommonTests, HandlerTestCase):

    def test_header(self):
        response = self.download()
        self.assertEqual(response['X-Accel-Redirect'], '/default/report.txt')
        self.assertEqual(response.content, b'')

    def test_header_is_url_encoded(self):
        self.store_as('default', 'r\u00e9sum\u00e9 100% #1?.txt')
        self.assertEqual(self.download()['X-Accel-Redirect'],
                         '/default/r%C3%A9sum%C3%A9%20100%25%20%231%3F.txt')


@override_settings(PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.x_sendfile')
class XSendfileTests(CommonTests, HandlerTestCase):

    def test_header(self):
        response = self.download()
        self.assertEqual(response['X-Sendfile'], self.document.default.path)
        self.assertEqual(response.content, b'')

    def test_header_is_sent_as_utf_8(self):
        self.store_as('default', 'r\u00e9sum\u00e9 \u043e\u0442\u0447\u0435\u0442 100%.txt')
        # Servers send header values as Latin-1, so this is what goes over the wire.
        self.assertEqual(self.download()['X-Sendfile'].encode('latin-1'),
                         self.document.default.path.encode('utf-8'))
