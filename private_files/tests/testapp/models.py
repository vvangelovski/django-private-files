from django.db import models

from private_files.models.fields import PrivateFileField
from private_files.tests.testapp.storage import RemoteStorage


def is_owner(request, instance):
    return request.user.is_authenticated and instance.owner_id == request.user.pk


class Document(models.Model):
    """One field for each way of configuring a PrivateFileField."""
    owner = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    default = PrivateFileField(upload_to='default')
    owned = PrivateFileField(upload_to='owned', condition=is_owner)
    inline = PrivateFileField(upload_to='inline', attachment=False)
    single_use = PrivateFileField(upload_to='single_use', single_use=True)
    remote = PrivateFileField(upload_to='remote', storage=RemoteStorage())
    remote_inline = PrivateFileField(upload_to='remote', storage=RemoteStorage(), attachment=False)
