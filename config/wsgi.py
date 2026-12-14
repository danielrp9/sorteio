"""
WSGI config for config project.
Pronto para uso no PythonAnywhere e servidores WSGI padrão.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

application = get_wsgi_application()
