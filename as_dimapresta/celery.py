import os

from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'as_dimapresta.settings')

app = Celery('as_dimapresta')
# namespace='CELERY' : Celery lit les settings Django préfixés CELERY_ (déjà présents
# dans settings.py — CELERY_BROKER_URL, CELERY_RESULT_BACKEND, etc.), rien à dupliquer ici.
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()
