from django.urls import include, path

urlpatterns = [
    path('private_files/', include('private_files.urls')),
]
