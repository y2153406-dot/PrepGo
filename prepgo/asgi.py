"""ASGI config for PrepGo."""

import os
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "prepgo.settings")
application = get_asgi_application()
