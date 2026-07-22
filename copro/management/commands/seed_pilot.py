import secrets

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from copro.models import Residence

User = get_user_model()

PILOT_ACCOUNTS = [
    ('gestionnaire_pilote', 'Gestionnaire'),
    ('syndic_pilote', 'Syndic'),
    ('cs_pilote', 'CS'),
]


class Command(BaseCommand):
    help = (
        "Crée une résidence pilote et un compte par rôle interne "
        "(Gestionnaire/Syndic/CS), rattachés à cette résidence."
    )

    def handle(self, *args, **options):
        residence, created = Residence.objects.get_or_create(nom='Résidence Pilote')
        self.stdout.write(f"Résidence: {residence.nom} ({'créée' if created else 'déjà présente'})")

        for username, group_name in PILOT_ACCOUNTS:
            group, _ = Group.objects.get_or_create(name=group_name)
            user, user_created = User.objects.get_or_create(username=username)
            if user_created:
                password = secrets.token_urlsafe(12)
                user.set_password(password)
                user.save()
                self.stdout.write(f"  {username} ({group_name}): créé — mot de passe : {password}")
            else:
                self.stdout.write(f"  {username} ({group_name}): déjà présent")
            user.groups.add(group)
            residence.utilisateurs.add(user)
