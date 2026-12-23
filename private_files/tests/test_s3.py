from unittest import mock, skipUnless
from urllib.parse import parse_qs, urlsplit

from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings

from private_files import pre_download
from private_files.tests.base import PrivateFilesTestCase
from private_files.tests.testapp.models import Document
from private_files.tests.testapp.storage import RemoteStorage

try:
    from storages.backends.s3 import S3Storage
except ImportError:
    S3Storage = None


@override_settings(PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.s3_redirect')
class S3RedirectTests(PrivateFilesTestCase):

    def get(self, field_name='remote'):
        return self.client.get(getattr(self.document, field_name).url)

    def location(self, field_name='remote'):
        response = self.get(field_name)
        self.assertEqual(response.status_code, 302)
        url = urlsplit(response['Location'])
        return url, {key: value[0] for key, value in parse_qs(url.query).items()}

    def test_own_link_does_not_lead_to_the_storage(self):
        self.assertEqual(str(self.document.remote.url),
                         '/private_files/testapp/document/remote/%s/report.txt' % self.document.pk)

    def test_refused_without_a_signed_link(self):
        response = self.get()
        self.assertEqual(response.status_code, 403)
        self.assertFalse(response.has_header('Location'))
        self.assertNotIn(b'Signature', response.content)

    def test_redirects_to_a_signed_link(self):
        self.log_in(self.owner)
        url, query = self.location()
        self.assertEqual((url.netloc, url.path), ('bucket.example.com', '/remote/report.txt'))
        self.assertEqual(query['Signature'], 'abc')

    def test_link_expires_after_a_minute(self):
        self.log_in(self.owner)
        self.assertEqual(self.location()[1]['Expires'], '60')

    @override_settings(PRIVATE_DOWNLOAD_LINK_SECONDS=5)
    def test_link_lifetime_setting(self):
        self.log_in(self.owner)
        self.assertEqual(self.location()[1]['Expires'], '5')

    def test_redirect_is_not_cached(self):
        self.log_in(self.owner)
        self.assertIn('no-store', self.get()['Cache-Control'])

    def test_attachment(self):
        self.log_in(self.owner)
        self.document.remote = 'remote/r\u00e9sum\u00e9 1.txt'
        self.document.save()
        self.assertEqual(self.location()[1]['ResponseContentDisposition'],
                         "attachment; filename*=utf-8''r%C3%A9sum%C3%A9%201.txt")

    def test_not_an_attachment(self):
        self.log_in(self.owner)
        self.assertNotIn('ResponseContentDisposition', self.location('remote_inline')[1])

    def test_unsigned_link_is_an_error(self):
        self.log_in(self.owner)
        with mock.patch.object(RemoteStorage, 'signed', False):
            with self.assertRaisesMessage(ImproperlyConfigured, 'not signed'):
                self.get()

    def test_signal_is_sent(self):
        received = []

        def receive(field_name, **kwargs):
            received.append(field_name)

        pre_download.connect(receive, sender=Document)
        self.addCleanup(pre_download.disconnect, receive, sender=Document)
        self.log_in(self.owner)
        self.get()
        self.assertEqual(received, ['remote'])


@skipUnless(S3Storage, 'django-storages with S3 support is not installed')
@override_settings(PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.s3_redirect')
class DjangoStoragesTests(PrivateFilesTestCase):
    """With the real storage. Signing a link needs no connection."""

    def get(self, **options):
        self.log_in(self.owner)
        storage = S3Storage(bucket_name='bucket', region_name='eu-west-1', access_key='key', secret_key='secret',
                            **options)
        with mock.patch.object(Document._meta.get_field('remote'), 'storage', storage):
            return self.client.get(self.document.remote.url)

    def test_signed_link(self):
        for version, signature in [('s3v4', 'X-Amz-Signature'), ('s3', 'Signature')]:
            with self.subTest(version=version):
                query = parse_qs(urlsplit(self.get(signature_version=version)['Location']).query)
                self.assertIn(signature, query)
                self.assertEqual(query['response-content-disposition'], ['attachment; filename="report.txt"'])

    def test_unsigned_links_are_an_error(self):
        for options in [{'querystring_auth': False}, {'custom_domain': 'cdn.example.com'}]:
            with self.subTest(options=options), self.assertRaises(ImproperlyConfigured):
                self.get(**options)
