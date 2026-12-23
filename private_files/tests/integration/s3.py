"""Downloads from a local S3 emulator, moto. It does not check signatures or when links expire."""
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import boto3
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.test import LiveServerTestCase, override_settings
from moto.server import ThreadedMotoServer
from storages.backends.s3 import S3Storage

from private_files.tests.testapp.models import Document

KEYS = {'aws_access_key_id': 'key', 'aws_secret_access_key': 'secret', 'region_name': 'us-east-1'}


@override_settings(PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.s3_redirect')
class S3Tests(LiveServerTestCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        server = ThreadedMotoServer(ip_address='127.0.0.1', port=0)
        server.start()
        cls.addClassCleanup(server.stop)
        endpoint = 'http://127.0.0.1:%s' % server.get_host_and_port()[1]
        boto3.client('s3', endpoint_url=endpoint, **KEYS).create_bucket(Bucket='bucket')
        storage = S3Storage(bucket_name='bucket', endpoint_url=endpoint, addressing_style='path',
                            signature_version='s3v4', access_key='key', secret_key='secret', region_name='us-east-1')
        patcher = mock.patch.object(Document._meta.get_field('remote'), 'storage', storage)
        patcher.start()
        cls.addClassCleanup(patcher.stop)

    def setUp(self):
        self.user = User.objects.create_user('user', password='password')
        self.document = Document(owner=self.user)
        self.document.remote.save('r\u00e9sum\u00e9.txt', ContentFile(b'private content'))

    def get(self, logged_in=False):
        headers = {}
        if logged_in:
            self.client.force_login(self.user)
            headers['Cookie'] = 'sessionid=' + self.client.cookies['sessionid'].value
        return urlopen(Request(self.live_server_url + str(self.document.remote.url), headers=headers), timeout=10)

    def test_refused(self):
        with self.assertRaises(HTTPError) as context:
            self.get()
        with context.exception as error:
            self.assertEqual(error.code, 403)
            self.assertNotIn(b'private content', error.read())

    def test_allowed(self):
        with self.get(logged_in=True) as response:
            self.assertIn('/bucket/remote/', response.url)
            self.assertEqual(response.read(), b'private content')
            self.assertEqual(response.headers['Content-Disposition'],
                             "attachment; filename*=utf-8''r%C3%A9sum%C3%A9.txt")
