import django

from .models.fields import PrivateFileField
from .signals import pre_download

__version__ = '2.0.0'

if django.VERSION < (3, 2):
    default_app_config = 'private_files.apps.PrivateFilesConfig'

__all__ = ['PrivateFileField', 'pre_download']
