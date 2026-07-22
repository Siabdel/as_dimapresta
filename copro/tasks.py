
from celery import shared_task
from reportlab.pdfgen import canvas
from io import BytesIO
from django.contrib.auth import get_user_model
from .models import Incident

User = get_user_model()

@shared_task
def generate_incident_report_pdf(user_id, incident_ids):
    user = User.objects.get(pk=user_id)
    incidents = Incident.objects.filter(pk__in=incident_ids)
    buffer = BytesIO()
    p = canvas.Canvas(buffer)
    p.drawString(100, 750, f"Rapport d'incidents pour {user.username}")
    y = 700
    for inc in incidents:
        p.drawString(100, y, f"- {inc.titre} ({inc.statut})")
        y -= 20
    p.save()
    buffer.seek(0)
    return buffer.getvalue()  # peut être sauvegardé ou renvoyé en base64