from django.urls import re_path

from .views import get_file

urlpatterns = [
    re_path(r'^(.+)/(.+)/(.+)/(.+)/(.+)$', get_file, name='private_files-file'),
]
