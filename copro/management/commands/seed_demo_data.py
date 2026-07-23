from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError

from copro.models import Action, Incident, Prestataire, Projet, Residence

User = get_user_model()

DEMO_PASSWORDS = {
    'gestionnaire_pilote': 'Demo-2026-gest',
    'syndic_pilote': 'Demo-2026-syndic',
    'cs_pilote': 'Demo-2026-cs',
    'dmr_pilote': 'Demo-2026-dmr',
}


class Command(BaseCommand):
    help = (
        "Peuple des données de démonstration lisibles sur la Résidence Pilote "
        "(voir seed_pilot) + le prestataire DMR (voir fixture prestataires) : fixe "
        "des mots de passe connus sur les 3 comptes pilotes, crée un compte de "
        "connexion pour DMR (aucun n'existe par défaut — Prestataire.utilisateur est "
        "vide dans la fixture), crée un Projet, un Incident et une Action. Idempotent. "
        "Usage démo/dev uniquement — les mots de passe sont fixes et ne doivent "
        "jamais être utilisés en production."
    )

    def handle(self, *args, **options):
        try:
            residence = Residence.objects.get(nom='Résidence Pilote')
        except Residence.DoesNotExist:
            raise CommandError("Résidence Pilote absente — lancer `manage.py seed_pilot` d'abord.")

        try:
            dmr = Prestataire.objects.get(nom='DMR')
            damn = Prestataire.objects.get(nom='DAMN')
        except Prestataire.DoesNotExist:
            raise CommandError(
                "Prestataires DMR/DAMN absents — lancer `manage.py loaddata prestataires` d'abord."
            )

        if dmr.utilisateur_id is None:
            prestataire_group, _ = Group.objects.get_or_create(name='Prestataire')
            dmr_user, created = User.objects.get_or_create(username='dmr_pilote')
            dmr_user.groups.add(prestataire_group)
            dmr.utilisateur = dmr_user
            dmr.save(update_fields=['utilisateur'])
            self.stdout.write(f"Compte dmr_pilote lié à DMR ({'créé' if created else 'déjà présent'})")

        for username, password in DEMO_PASSWORDS.items():
            try:
                user = User.objects.get(username=username)
            except User.DoesNotExist:
                raise CommandError(f"Compte {username} absent — lancer `manage.py seed_pilot` d'abord.")
            user.set_password(password)
            user.save()
            self.stdout.write(f"  {username}: mot de passe de démo appliqué ({password})")

        gestionnaire = User.objects.get(username='gestionnaire_pilote')

        projet, created = Projet.objects.get_or_create(
            residence=residence, prestataire=dmr, type='annuel',
            description='Entretien espaces verts 2026',
            defaults={'date_debut': date.today()},
        )
        self.stdout.write(f"Projet: {projet.description} ({'créé' if created else 'déjà présent'})")

        incident, created = Incident.objects.get_or_create(
            residence=residence, projet=projet, titre='Pelouse non tondue depuis 3 semaines',
            defaults={
                'description': 'Signalé par plusieurs résidents lors du conseil syndical.',
                'priorite': 'haute',
                'createur': gestionnaire,
            },
        )
        self.stdout.write(f"Incident: {incident.titre} ({'créé' if created else 'déjà présent'})")

        action, created = Action.objects.get_or_create(
            projet=projet, description='Relancer DMR par email',
            defaults={'responsable': gestionnaire, 'echeance': date.today() + timedelta(days=3)},
        )
        self.stdout.write(f"Action: {action.description} ({'créée' if created else 'déjà présente'})")

        # Un 2e projet/incident chez un AUTRE prestataire (DAMN) : sans ça, le seul
        # incident de démo appartient déjà à DMR et le cloisonnement par prestataire
        # (le point le plus démonstratif de l'app) ne se voit pas — DMR et un rôle
        # interne verraient exactement le même total.
        projet_damn, created = Projet.objects.get_or_create(
            residence=residence, prestataire=damn, type='annuel',
            description='Contrôle d\'accès et vidéosurveillance 2026',
            defaults={'date_debut': date.today()},
        )
        self.stdout.write(f"Projet: {projet_damn.description} ({'créé' if created else 'déjà présent'})")

        incident_damn, created = Incident.objects.get_or_create(
            residence=residence, projet=projet_damn, titre='Caméra du hall B hors service',
            defaults={
                'description': 'Écran noir depuis ce matin, à vérifier par DAMN.',
                'priorite': 'moyenne',
                'createur': gestionnaire,
            },
        )
        self.stdout.write(f"Incident: {incident_damn.titre} ({'créé' if created else 'déjà présent'})")

        self.stdout.write(self.style.SUCCESS(
            'Données de démo prêtes : Gestionnaire/Syndic/CS voient 2 incidents ouverts, '
            'DMR (dmr_pilote) n\'en voit qu\'1 (le sien) — c\'est le point à montrer.'
        ))
