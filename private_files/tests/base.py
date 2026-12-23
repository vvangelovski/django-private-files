import os
import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings

from private_files.tests.testapp.models import Document


class PrivateFilesTestCase(TestCase):
    content = b'private content'

    def setUp(self):
        media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media_root)
        settings_override = override_settings(MEDIA_ROOT=media_root)
        settings_override.enable()
        self.addCleanup(settings_override.disable)
        cache.clear()

        self.owner = User.objects.create_user('owner', password='password')
        self.other = User.objects.create_user('other', password='password')
        self.document = Document(owner=self.owner)
        for field_name in ('default', 'owned', 'inline', 'single_use', 'remote', 'remote_inline'):
            getattr(self.document, field_name).save('report.txt', ContentFile(self.content), save=False)
        self.document.save()

    def log_in(self, user):
        self.assertTrue(self.client.login(username=user.username, password='password'))

    def store_as(self, field_name, name):
        """Point the field to a file called exactly `name`, without the clean-up that storages do."""
        field_file = getattr(self.document, field_name)
        full_name = '%s/%s' % (field_name, name)
        path = field_file.storage.path(full_name)
        with open(path, 'wb') as f:
            f.write(self.content)
        self.assertTrue(os.path.exists(path))
        setattr(self.document, field_name, full_name)
        self.document.save()
