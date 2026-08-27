import os

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'devcastle.settings')
os.environ.setdefault('VERCEL', '1')

from django.core.wsgi import get_wsgi_application

app = get_wsgi_application()