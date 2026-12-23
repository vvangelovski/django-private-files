from django.conf.urls import include

from private_files.compat import re_path

urlpatterns = [
    re_path(r'^private_files/', include('private_files.urls')),
]
