"""Downloads through real web servers. They have to be installed, see the README."""
import http.client
import os
import shutil
import socket
import subprocess
import tempfile
import time
from urllib.parse import quote

from django.contrib.auth.models import User
from django.test import LiveServerTestCase, override_settings

from private_files.tests.testapp.models import Document

CONTENT = os.urandom(1024 * 1024)


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


class ServerTests:
    """The browser talks to the web server, which passes requests on to Django."""
    names = ['report.txt', 'annual report.txt', 'r\u00e9sum\u00e9 \u043e\u0442\u0447\u0435\u0442.txt', '100% sure.txt']

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.root = os.path.realpath(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.root)
        cls.media = os.path.join(cls.root, 'files')
        for folder in ('default', 'public'):
            os.makedirs(os.path.join(cls.media, folder))
        media_settings = override_settings(MEDIA_ROOT=cls.media)
        media_settings.enable()
        cls.addClassCleanup(media_settings.disable)
        cls.start_server()

    @classmethod
    def start_server(cls):
        cls.port = free_port()
        with open(os.path.join(os.path.dirname(__file__), cls.config)) as f:
            config = f.read()
        for name, value in [('ROOT', cls.root), ('MEDIA', cls.media), ('PORT', cls.port),
                            ('DJANGO_PORT', cls.server_thread.port)]:
            config = config.replace('@%s@' % name, str(value))
        config_path = os.path.join(cls.root, 'server.conf')
        with open(config_path, 'w') as f:
            f.write(config)

        with open(os.path.join(cls.root, 'output.log'), 'w') as output:
            process = subprocess.Popen(cls.command + [config_path], stdout=output, stderr=output)
        cls.addClassCleanup(process.wait)
        cls.addClassCleanup(process.terminate)
        for _ in range(100):
            if process.poll() is not None:
                break
            try:
                socket.create_connection(('127.0.0.1', cls.port)).close()
                return
            except OSError:
                time.sleep(0.1)
        raise RuntimeError('%s did not start:\n%s' % (cls.command[0], cls.log()))

    @classmethod
    def log(cls):
        text = ''
        for name in ('output.log', 'error.log'):
            path = os.path.join(cls.root, name)
            if os.path.exists(path):
                with open(path, errors='replace') as f:
                    text += f.read()
        return text

    def setUp(self):
        self.user = User.objects.create_user('user', password='password')

    def create(self, name):
        for folder in ('default', 'public'):
            with open(os.path.join(self.media, folder, name), 'wb') as f:
                f.write(CONTENT)
        return Document.objects.create(owner=self.user, default='default/' + name)

    def get(self, url, logged_in=False):
        headers = {}
        if logged_in:
            self.client.force_login(self.user)
            headers['Cookie'] = 'sessionid=' + self.client.cookies['sessionid'].value
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        self.addCleanup(connection.close)
        connection.request('GET', str(url), headers=headers)
        response = connection.getresponse()
        response.content = response.read()
        return response

    def assertStatus(self, response, *expected):
        self.assertIn(response.status, expected, self.log())

    def test_allowed(self):
        for name in self.names:
            with self.subTest(name=name):
                response = self.get(self.create(name).default.url, logged_in=True)
                self.assertStatus(response, 200)
                self.assertEqual(response.content, CONTENT)
                self.assertEqual(response.getheader('Content-Length'), str(len(CONTENT)))
                self.assertTrue(response.getheader('Content-Disposition').startswith('attachment; filename'))

    def test_location_of_the_file_is_not_shown(self):
        response = self.get(self.create('report.txt').default.url, logged_in=True)
        self.assertStatus(response, 200)
        self.assertIsNone(response.getheader('X-Accel-Redirect'))
        self.assertIsNone(response.getheader('X-Sendfile'))

    def test_refused(self):
        response = self.get(self.create('report.txt').default.url)
        self.assertStatus(response, 403)
        self.assertNotEqual(response.content, CONTENT)

    def test_direct_addresses_are_blocked(self):
        for name in self.names:
            self.create(name)
            for path in ('/media/default/', '/default/'):
                with self.subTest(path=path, name=name):
                    response = self.get(path + quote(name), logged_in=True)
                    self.assertStatus(response, 403, 404)
                    self.assertNotEqual(response.content, CONTENT)

    def test_disguised_direct_addresses_are_blocked(self):
        self.create('report.txt')
        for path in ['//default/report.txt', '/%64efault/report.txt', '/./default/report.txt', '/DEFAULT/report.txt',
                     '/public/../default/report.txt', '/public/%2e%2e/default/report.txt', '/default//report.txt',
                     '/public/..%2fdefault/report.txt', '/default%2freport.txt', '/default/./report.txt']:
            for prefix in ('/media', '/media/', '//media', ''):
                with self.subTest(path=prefix + path):
                    response = self.get(prefix + path, logged_in=True)
                    self.assertStatus(response, 301, 302, 307, 308, 400, 403, 404)
                    self.assertNotEqual(response.content, CONTENT)

    def test_public_files_are_served(self):
        self.create('report.txt')
        response = self.get('/media/public/report.txt')
        self.assertStatus(response, 200)
        self.assertEqual(response.content, CONTENT)


@override_settings(ALLOWED_HOSTS=['*'], PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.x_accel_redirect')
class NginxTests(ServerTests, LiveServerTestCase):
    config = 'nginx.conf'
    command = ['nginx', '-c']
    names = ServerTests.names + ['what? #1.txt']


@override_settings(ALLOWED_HOSTS=['*'], PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.x_sendfile')
class ApacheTests(ServerTests, LiveServerTestCase):
    config = 'apache.conf'
    command = ['apache2', '-D', 'FOREGROUND', '-f']


@override_settings(ALLOWED_HOSTS=['*'], PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.x_sendfile')
class LighttpdTests(ServerTests, LiveServerTestCase):
    config = 'lighttpd.conf'
    command = ['lighttpd', '-D', '-f']


@override_settings(ALLOWED_HOSTS=['*'], PRIVATE_DOWNLOAD_HANDLER='private_files.handlers.x_accel_redirect')
class CaddyTests(ServerTests, LiveServerTestCase):
    config = 'caddy.conf'
    command = ['caddy', 'run', '--adapter', 'caddyfile', '--config']
    names = NginxTests.names
