from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

ROLES = ['Prestataire', 'Gestionnaire', 'Syndic', 'CS']


class Command(BaseCommand):
    help = "Crée les 4 groupes de rôles du cahier des charges (Prestataire, Gestionnaire, Syndic, CS)."

    def handle(self, *args, **options):
        for name in ROLES:
            group, created = Group.objects.get_or_create(name=name)
            label = 'créé' if created else 'déjà présent'
            self.stdout.write(f"  {name}: {label}")
