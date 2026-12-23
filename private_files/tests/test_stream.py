from django.test import override_settings

from private_files.tests.base import PrivateFilesTestCase
from private_files.tests.test_handlers import CommonTests, HandlerTestCase
from private_files.tests.testapp.models import Document


@override_settings(PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.stream')
class StreamTests(CommonTests, HandlerTestCase):

    def test_content(self):
        self.assertEqual(b''.join(self.download().streaming_content), self.content)

    def test_content_encoding(self):
        self.store_as('default', 'report.txt.gz')
        response = self.download()
        self.assertEqual((response['Content-Type'], response['Content-Encoding']), ('text/plain', 'gzip'))

    def test_storage_without_paths(self):
        response = self.download('remote')
        self.assertEqual(b''.join(response.streaming_content), self.content)
        self.assertEqual(response['Content-Length'], str(len(self.content)))

    def test_file_is_closed_with_the_response(self):
        response = self.client.get(self.document.remote.url)
        opened = Document._meta.get_field('remote').storage.opened
        self.assertFalse(opened.closed)
        response.close()
        self.assertTrue(opened.closed)


@override_settings(PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.stream')
class StreamAccessTests(PrivateFilesTestCase):

    def test_refused(self):
        response = self.client.get(self.document.remote.url)
        self.assertEqual(response.status_code, 403)
        self.assertFalse(response.streaming)
