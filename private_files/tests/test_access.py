import re
import time

from django.apps import apps
from django.test import override_settings
from django.utils.http import http_date

from private_files import PrivateFileField, pre_download
from private_files.tests.base import PrivateFilesTestCase
from private_files.tests.testapp.models import Document

HANDLERS = [
    'private_files.handlers.basic',
    'private_files.handlers.x_accel_redirect',
    'private_files.handlers.x_sendfile',
]


class AccessTests(PrivateFilesTestCase):

    def assertAccess(self, field_name, status_code, **extra):
        for handler in HANDLERS:
            with self.subTest(handler=handler), override_settings(PRIVATE_DOWNLOAD_HANDLER=handler):
                response = self.client.get(getattr(self.document, field_name).url, **extra)
                self.assertEqual(response.status_code, status_code)
                if status_code != 200:
                    self.assertNotIn(self.content, response.content)
                    self.assertFalse(response.has_header('X-Accel-Redirect'))
                    self.assertFalse(response.has_header('X-Sendfile'))

    def test_default_rule_refuses_anonymous_users(self):
        self.assertAccess('default', 403)

    def test_default_rule_allows_any_logged_in_user(self):
        self.log_in(self.other)
        self.assertAccess('default', 200)

    def test_default_rule_refuses_after_logout(self):
        self.log_in(self.other)
        self.client.logout()
        self.assertAccess('default', 403)

    def test_default_rule_refuses_deactivated_users(self):
        self.log_in(self.other)
        self.other.is_active = False
        self.other.save()
        self.assertAccess('default', 403)

    def test_condition_allows(self):
        self.log_in(self.owner)
        self.assertAccess('owned', 200)

    def test_condition_refuses_other_users(self):
        self.log_in(self.other)
        self.assertAccess('owned', 403)

    def test_condition_refuses_anonymous_users(self):
        self.assertAccess('owned', 403)

    def test_refused_before_checking_if_modified_since(self):
        self.assertAccess('default', 403, HTTP_IF_MODIFIED_SINCE=http_date(time.time() + 60))

    def test_unknown_object_is_not_found(self):
        self.log_in(self.owner)
        url = str(self.document.default.url)
        self.document.delete()
        self.assertEqual(self.client.get(url).status_code, 404)


class SingleUseTests(PrivateFilesTestCase):

    def test_link_works_once(self):
        self.log_in(self.owner)
        url = str(self.document.single_use.url)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_link_without_key_is_refused(self):
        self.log_in(self.owner)
        url = str(self.document.single_use.url)
        self.assertEqual(self.client.get(url.split('?')[0]).status_code, 403)

    def test_link_with_wrong_key_is_refused(self):
        self.log_in(self.owner)
        url = str(self.document.single_use.url)
        self.assertEqual(self.client.get(re.sub('=.*', '=wrong', url)).status_code, 403)

    def test_key_does_not_replace_the_condition(self):
        self.assertEqual(self.client.get(str(self.document.single_use.url)).status_code, 403)

    def test_key_of_another_object_is_refused(self):
        self.log_in(self.owner)
        other = Document.objects.create(owner=self.owner, single_use=self.document.single_use.name)
        key = str(other.single_use.url).split('?')[1]
        url = str(self.document.single_use.url).split('?')[0]
        self.assertEqual(self.client.get(url + '?' + key).status_code, 403)

    def test_link_works_with_awkward_file_name(self):
        self.log_in(self.owner)
        self.store_as('single_use', 'r\u00e9sum\u00e9 100% #1?.txt')
        self.assertEqual(self.client.get(str(self.document.single_use.url)).status_code, 200)


class SignalTests(PrivateFilesTestCase):

    def setUp(self):
        super().setUp()
        self.received = []
        pre_download.connect(self.receive, sender=Document)
        self.addCleanup(pre_download.disconnect, self.receive, sender=Document)

    def receive(self, **kwargs):
        self.received.append((kwargs['instance'], kwargs['field_name'], kwargs['request'].user))

    def test_sent_when_access_is_allowed(self):
        self.log_in(self.owner)
        self.client.get(self.document.default.url)
        self.assertEqual(self.received, [(self.document, 'default', self.owner)])

    def test_not_sent_when_access_is_refused(self):
        self.client.get(self.document.default.url)
        self.assertEqual(self.received, [])


class FieldTests(PrivateFilesTestCase):

    def test_app_config_is_used(self):
        self.assertEqual(apps.get_app_config('private_files').verbose_name, 'Django Private Files')

    def test_migrations_keep_the_same_field_definition(self):
        field = Document._meta.get_field('owned')
        name, path, args, kwargs = field.deconstruct()
        self.assertEqual(path, 'private_files.models.fields.PrivateFileField')
        self.assertEqual((args, kwargs), ([], {'upload_to': 'owned'}))

    def test_field_is_importable_from_the_package(self):
        self.assertIsInstance(Document._meta.get_field('owned'), PrivateFileField)
