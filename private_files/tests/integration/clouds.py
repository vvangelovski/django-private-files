"""Downloads from local servers that behave like cloud storages. See the README for how to start them.

moto and the Google server do not check signatures or when links expire. Versity Gateway and Azurite do.
"""
import os
import time
from datetime import datetime, timedelta, timezone
from unittest import mock
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.test import LiveServerTestCase, override_settings

from private_files.tests.testapp.models import Document

CONTENT = b'private content' * 10000


class CloudTests:
    """Django checks the condition, the browser follows the redirect to the storage."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        patcher = mock.patch.object(Document._meta.get_field('remote'), 'storage', cls.create_storage())
        patcher.start()
        cls.addClassCleanup(patcher.stop)

    def setUp(self):
        self.user = User.objects.create_user('user', password='password')
        self.document = self.create('r\u00e9sum\u00e9.txt')

    def create(self, name):
        document = Document(owner=self.user)
        document.remote.save(name, ContentFile(CONTENT))
        return document

    def get(self, logged_in=False):
        headers = {}
        if logged_in:
            self.client.force_login(self.user)
            headers['Cookie'] = 'sessionid=' + self.client.cookies['sessionid'].value
        return urlopen(Request(self.live_server_url + str(self.document.remote.url), headers=headers), timeout=10)

    def assertRefused(self, function, *args):
        with self.assertRaises(HTTPError) as context:
            function(*args)
        with context.exception as error:
            self.assertIn(error.code, (400, 401, 403))
            self.assertNotIn(b'private content', error.read())

    def assertDownloads(self, response):
        self.assertEqual(response.read(), CONTENT)
        self.assertEqual(response.headers['Content-Disposition'],
                         "attachment; filename*=utf-8''" + quote(os.path.basename(self.document.remote.name)))

    def test_allowed(self):
        with self.get(logged_in=True) as response:
            self.assertNotEqual(urlsplit(response.url).netloc, urlsplit(self.live_server_url).netloc)
            self.assertDownloads(response)

    def test_refused(self):
        self.assertRefused(self.get)

    @override_settings(PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.stream')
    def test_streamed_by_django(self):
        with self.get(logged_in=True) as response:
            self.assertTrue(response.url.startswith(self.live_server_url))
            self.assertEqual(response.headers['Content-Length'], str(len(CONTENT)))
            self.assertDownloads(response)

    @override_settings(PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.stream')
    def test_streaming_refused(self):
        self.assertRefused(self.get)


class SignatureTests:
    """For servers that check the signature."""

    @override_settings(PRIVATE_DOWNLOAD_LINK_SECONDS=2)
    def test_signed_link_expires(self):
        with self.get(logged_in=True) as response:
            url = response.url
        time.sleep(3.5)
        self.assertRefused(urlopen, url)

    def test_signed_link_does_not_open_other_files(self):
        other = self.create('other.txt')
        with self.get(logged_in=True) as response:
            url = urlsplit(response.url)
        path = '%s/%s' % (url.path.rsplit('/', 1)[0], other.remote.name.split('/')[1])
        self.assertRefused(urlopen, url._replace(path=path).geturl())

    def test_no_access_without_a_signature(self):
        with self.get(logged_in=True) as response:
            url = response.url
        with self.assertRaises(HTTPError) as context:
            urlopen(url.split('?')[0])
        with context.exception as error:
            self.assertIn(error.code, (401, 403, 404, 409))


class S3Tests(CloudTests):

    @classmethod
    def create_s3_storage(cls, endpoint, key, secret):
        import boto3
        from storages.backends.s3 import S3Storage

        options = {'endpoint_url': endpoint, 'region_name': 'us-east-1'}
        client = boto3.client('s3', aws_access_key_id=key, aws_secret_access_key=secret, **options)
        if 'files' not in [bucket['Name'] for bucket in client.list_buckets()['Buckets']]:
            client.create_bucket(Bucket='files')
        return S3Storage(bucket_name='files', access_key=key, secret_key=secret, addressing_style='path',
                         signature_version='s3v4', **options)


@override_settings(PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.s3_redirect')
class MotoTests(S3Tests, LiveServerTestCase):

    @classmethod
    def create_storage(cls):
        from moto.server import ThreadedMotoServer

        server = ThreadedMotoServer(ip_address='127.0.0.1', port=0)
        server.start()
        cls.addClassCleanup(server.stop)
        return cls.create_s3_storage('http://127.0.0.1:%s' % server.get_host_and_port()[1], 'key', 'secret')


@override_settings(PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.s3_redirect')
class VersityTests(S3Tests, SignatureTests, LiveServerTestCase):

    @classmethod
    def create_storage(cls):
        return cls.create_s3_storage('http://127.0.0.1:7070', 'testkey', 'testsecret')


@override_settings(PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.azure_redirect')
class AzuriteTests(CloudTests, SignatureTests, LiveServerTestCase):

    @classmethod
    def create_storage(cls):
        from azure.core.exceptions import ResourceExistsError
        from azure.storage.blob import BlobServiceClient
        from storages.backends.azure_storage import AzureStorage

        # Every Azurite has this account, the client knows its key.
        connection_string = 'UseDevelopmentStorage=true'
        client = BlobServiceClient.from_connection_string(connection_string)
        try:
            client.create_container('files')
        except ResourceExistsError:
            pass
        return AzureStorage(connection_string=connection_string, account_name=client.credential.account_name,
                            account_key=client.credential.account_key, azure_container='files')


@override_settings(PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.gcs_redirect')
class GoogleTests(CloudTests, LiveServerTestCase):
    endpoint = 'http://127.0.0.1:4443'

    @classmethod
    def create_storage(cls):
        from google.auth.crypt import Signer
        from google.cloud.exceptions import Conflict
        from google.oauth2.service_account import Credentials
        from storages.backends.gcloud import GoogleCloudStorage

        class LocalCredentials(Credentials):
            def refresh(self, request):
                self.token = 'token'
                self.expiry = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1)

        environment = mock.patch.dict('os.environ', STORAGE_EMULATOR_HOST=cls.endpoint)
        environment.start()
        cls.addClassCleanup(environment.stop)
        signer = mock.Mock(spec=Signer, key_id='key')
        signer.sign.return_value = b'signature'
        storage = GoogleCloudStorage(bucket_name='files', project_id='project',
                                     credentials=LocalCredentials(signer, 'test@example.com', cls.endpoint))
        try:
            storage.client.create_bucket('files')
        except Conflict:
            pass
        return storage

    def assertDownloads(self, response):
        # The server ignores the file name in the link.
        self.assertEqual(response.read(), CONTENT)
