from django.dispatch import Signal

# Sent with instance, field_name and request.
pre_download = Signal()
