from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Action, Incident, Prestataire, Projet, Residence

User = get_user_model()


class ActionValidationCSPermissionTests(APITestCase):
    """Régression P0-5 : la validation d'une Action (validation_CS) doit rester
    accessible à CS, Gestionnaire et Syndic (cahier des charges §3), pas seulement
    à Gestionnaire/Syndic comme le faisait le bug (elif jamais atteint)."""

    def setUp(self):
        for name in ['CS', 'Gestionnaire', 'Syndic', 'Prestataire']:
            Group.objects.get_or_create(name=name)

        self.cs_user = self._make_user('cs', 'CS')
        self.gestionnaire_user = self._make_user('gestionnaire', 'Gestionnaire')
        self.syndic_user = self._make_user('syndic', 'Syndic')
        self.prestataire_user = self._make_user('prestataire', 'Prestataire')
        self.no_group_user = User.objects.create_user(username='sans_role', password='x')

        self.residence = Residence.objects.create(nom='Résidence Test')
        self.residence.utilisateurs.set([self.cs_user, self.gestionnaire_user, self.syndic_user])

        self.prestataire = Prestataire.objects.create(
            nom='DMR', specialite='Jardinage & espaces verts', utilisateur=self.prestataire_user,
        )
        self.projet = Projet.objects.create(
            type='annuel',
            residence=self.residence,
            prestataire=self.prestataire,
            description='Contrat DMR 2026',
            date_debut=date.today(),
        )
        self.action = Action.objects.create(
            projet=self.projet,
            responsable=self.gestionnaire_user,
            description="Vérifier l'arrosage",
            echeance=date.today(),
        )

    def _make_user(self, username, group_name):
        user = User.objects.create_user(username=username, password='x')
        user.groups.add(Group.objects.get(name=group_name))
        return user

    def _patch_validation(self, user):
        self.client.force_authenticate(user=user)
        url = reverse('action-valider', args=[self.action.id])
        return self.client.patch(url, {'validation_CS': True}, format='json')

    def test_cs_can_validate_action(self):
        response = self._patch_validation(self.cs_user)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.action.refresh_from_db()
        self.assertTrue(self.action.validation_CS)
        self.assertIsNotNone(self.action.date_validation)

    def test_gestionnaire_can_validate_action(self):
        response = self._patch_validation(self.gestionnaire_user)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_syndic_can_validate_action(self):
        response = self._patch_validation(self.syndic_user)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_prestataire_cannot_validate_action(self):
        response = self._patch_validation(self.prestataire_user)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_authenticated_user_without_role_cannot_validate_action(self):
        response = self._patch_validation(self.no_group_user)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_prestataire_cannot_update_other_fields(self):
        self.client.force_authenticate(user=self.prestataire_user)
        url = reverse('action-detail', args=[self.action.id])
        response = self.client.patch(url, {'description': 'Changement non autorisé'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_gestionnaire_can_update_other_fields(self):
        self.client.force_authenticate(user=self.gestionnaire_user)
        url = reverse('action-detail', args=[self.action.id])
        response = self.client.patch(url, {'description': 'Arrosage vérifié ce matin'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_cs_cannot_use_generic_patch_to_validate(self):
        """Régression sur la faille d'élévation de privilège corrigée le 2026-07-22 :
        CS n'a plus aucune permission d'écriture sur le endpoint générique, même en
        envoyant validation_CS dans le body — seule l'action dédiée /valider/ le peut."""
        self.client.force_authenticate(user=self.cs_user)
        url = reverse('action-detail', args=[self.action.id])
        response = self.client.patch(url, {'validation_CS': True}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.action.refresh_from_db()
        self.assertFalse(self.action.validation_CS)

    def test_valider_ignores_extra_fields_sent_alongside_validation_cs(self):
        """La faille corrigée le 2026-07-22 permettait à un CS de faire passer d'autres
        champs (description, responsable, échéance...) en même temps que validation_CS
        dans un PATCH générique. ActionValidationSerializer ne déclare que validation_CS
        en écriture : toute autre clé du body est silencieusement ignorée par DRF."""
        original_description = self.action.description
        original_responsable_id = self.action.responsable_id
        self.client.force_authenticate(user=self.cs_user)
        url = reverse('action-valider', args=[self.action.id])
        response = self.client.patch(
            url,
            {
                'validation_CS': True,
                'description': 'Modifié en douce par CS',
                'responsable': self.prestataire_user.id,
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.action.refresh_from_db()
        self.assertTrue(self.action.validation_CS)
        self.assertEqual(self.action.description, original_description)
        self.assertEqual(self.action.responsable_id, original_responsable_id)


class PrestataireModelTests(APITestCase):
    """Régression P1-4 : Prestataire est un modèle dédié (nom/spécialité/contact),
    distinct du compte de connexion — Projet.prestataire pointe vers Prestataire,
    pas vers User."""

    def test_prestataire_est_une_entite_distincte_du_compte_utilisateur(self):
        user = User.objects.create_user(username='dmr_compte', password='x')
        prestataire = Prestataire.objects.create(
            nom='DMR', specialite='Jardinage & espaces verts',
            contact_email='contact@dmr.example', utilisateur=user,
        )
        residence = Residence.objects.create(nom='Résidence Test')
        projet = Projet.objects.create(
            type='annuel', residence=residence, prestataire=prestataire,
            description='Contrat DMR 2026', date_debut=date.today(),
        )
        self.assertEqual(projet.prestataire, prestataire)
        self.assertEqual(projet.prestataire.nom, 'DMR')
        self.assertEqual(user.prestataire, prestataire)  # related_name='prestataire'

    def test_compte_utilisateur_sans_prestataire_lie(self):
        user = User.objects.create_user(username='sans_fiche', password='x')
        self.assertIsNone(getattr(user, 'prestataire', None))


class IncidentCreationByPrestataireTests(APITestCase):
    """Régression P1-5 : le cahier des charges §3 autorise un Prestataire à créer
    un incident, mais seulement sur ses propres tickets (son propre projet) — pas
    sur celui d'un autre prestataire, ni en incident indépendant (sans projet)."""

    def setUp(self):
        for name in ['CS', 'Gestionnaire', 'Syndic', 'Prestataire']:
            Group.objects.get_or_create(name=name)

        self.residence = Residence.objects.create(nom='Résidence Test')

        self.dmr_user = User.objects.create_user(username='dmr', password='x')
        self.dmr_user.groups.add(Group.objects.get(name='Prestataire'))
        self.dmr = Prestataire.objects.create(nom='DMR', utilisateur=self.dmr_user)
        self.projet_dmr = Projet.objects.create(
            type='annuel', residence=self.residence, prestataire=self.dmr,
            description='Contrat DMR 2026', date_debut=date.today(),
        )

        self.damn_user = User.objects.create_user(username='damn', password='x')
        self.damn_user.groups.add(Group.objects.get(name='Prestataire'))
        self.damn = Prestataire.objects.create(nom='DAMN', utilisateur=self.damn_user)
        self.projet_damn = Projet.objects.create(
            type='annuel', residence=self.residence, prestataire=self.damn,
            description='Contrat DAMN 2026', date_debut=date.today(),
        )

        self.gestionnaire_user = User.objects.create_user(username='gestionnaire', password='x')
        self.gestionnaire_user.groups.add(Group.objects.get(name='Gestionnaire'))
        self.residence.utilisateurs.add(self.gestionnaire_user)

    def _create_incident(self, user, projet=None, residence=None):
        self.client.force_authenticate(user=user)
        data = {'titre': 'Tondeuse en panne', 'description': 'La tondeuse ne démarre plus'}
        if projet is not None:
            data['projet'] = projet.id
        if residence is not None:
            data['residence'] = residence.id
        return self.client.post(reverse('incident-list'), data, format='json')

    def test_prestataire_peut_creer_un_incident_sur_son_propre_projet(self):
        response = self._create_incident(self.dmr_user, self.projet_dmr)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        incident = Incident.objects.get(pk=response.data['id'])
        self.assertEqual(incident.createur, self.dmr_user)
        self.assertEqual(incident.projet, self.projet_dmr)
        self.assertEqual(incident.residence, self.residence)

    def test_prestataire_ne_peut_pas_creer_un_incident_sur_le_projet_dun_autre_prestataire(self):
        response = self._create_incident(self.dmr_user, self.projet_damn)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_prestataire_ne_peut_pas_creer_un_incident_independant(self):
        response = self._create_incident(self.dmr_user, projet=None, residence=self.residence)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_gestionnaire_peut_toujours_creer_un_incident_independant(self):
        response = self._create_incident(self.gestionnaire_user, projet=None, residence=self.residence)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_gestionnaire_ne_peut_pas_creer_un_incident_sur_une_residence_non_geree(self):
        autre_residence = Residence.objects.create(nom='Autre résidence')
        response = self._create_incident(self.gestionnaire_user, projet=None, residence=autre_residence)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_prestataire_ne_voit_que_les_incidents_de_son_propre_projet(self):
        incident_dmr = Incident.objects.create(
            titre='Fuite goutte-à-goutte', description='...', residence=self.residence,
            projet=self.projet_dmr, createur=self.gestionnaire_user,
        )
        Incident.objects.create(
            titre='Portail bloqué', description='...', residence=self.residence,
            projet=self.projet_damn, createur=self.gestionnaire_user,
        )
        self.client.force_authenticate(user=self.dmr_user)
        response = self.client.get(reverse('incident-list'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [item['id'] for item in response.data]
        self.assertEqual(ids, [incident_dmr.id])


class IncidentWritePermissionTests(APITestCase):
    """Régression sur le trou de permission corrigé le 2026-07-22 : le cahier des charges
    §3 dit « Modifier incident : NON » pour Prestataire ET CS. Avant correction, seul
    IsAuthenticated + le scoping du queryset s'appliquaient sur IncidentViewSet — rien
    n'empêchait un Prestataire ou un CS de PATCH/DELETE un incident de son périmètre."""

    def setUp(self):
        for name in ['CS', 'Gestionnaire', 'Syndic', 'Prestataire']:
            Group.objects.get_or_create(name=name)

        self.cs_user = self._make_user('cs', 'CS')
        self.gestionnaire_user = self._make_user('gestionnaire', 'Gestionnaire')
        self.prestataire_user = self._make_user('dmr', 'Prestataire')

        self.residence = Residence.objects.create(nom='Résidence Test')
        self.residence.utilisateurs.set([self.cs_user, self.gestionnaire_user])

        self.prestataire = Prestataire.objects.create(nom='DMR', utilisateur=self.prestataire_user)
        self.projet = Projet.objects.create(
            type='annuel', residence=self.residence, prestataire=self.prestataire,
            description='Contrat DMR 2026', date_debut=date.today(),
        )
        self.incident = Incident.objects.create(
            titre='Tondeuse en panne', description='...', residence=self.residence,
            projet=self.projet, createur=self.gestionnaire_user,
        )

    def _make_user(self, username, group_name):
        user = User.objects.create_user(username=username, password='x')
        user.groups.add(Group.objects.get(name=group_name))
        return user

    def test_prestataire_cannot_patch_incident_on_own_project(self):
        self.client.force_authenticate(user=self.prestataire_user)
        url = reverse('incident-detail', args=[self.incident.id])
        response = self.client.patch(url, {'titre': 'Modifié par le prestataire'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_prestataire_cannot_delete_incident_on_own_project(self):
        self.client.force_authenticate(user=self.prestataire_user)
        url = reverse('incident-detail', args=[self.incident.id])
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_cs_cannot_patch_incident(self):
        self.client.force_authenticate(user=self.cs_user)
        url = reverse('incident-detail', args=[self.incident.id])
        response = self.client.patch(url, {'titre': 'Modifié par le CS'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_cs_cannot_delete_incident(self):
        self.client.force_authenticate(user=self.cs_user)
        url = reverse('incident-detail', args=[self.incident.id])
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_gestionnaire_can_still_patch_incident(self):
        self.client.force_authenticate(user=self.gestionnaire_user)
        url = reverse('incident-detail', args=[self.incident.id])
        response = self.client.patch(url, {'titre': 'Modifié par le gestionnaire'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_gestionnaire_can_still_delete_incident(self):
        self.client.force_authenticate(user=self.gestionnaire_user)
        url = reverse('incident-detail', args=[self.incident.id])
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)


class ResidenceScopingTests(APITestCase):
    """Nouveau (2026-07-22) : introduction du modèle Residence pour le multi-site. Un
    Gestionnaire/Syndic/CS rattaché à une résidence ne doit voir/modifier ni les Projets,
    ni les Incidents, ni les Relevés d'une résidence à laquelle il n'est pas rattaché —
    seule leur appartenance à `Residence.utilisateurs` en décide, pas leur rôle seul."""

    def setUp(self):
        for name in ['CS', 'Gestionnaire', 'Syndic', 'Prestataire']:
            Group.objects.get_or_create(name=name)

        self.gestionnaire_a = User.objects.create_user(username='gest_a', password='x')
        self.gestionnaire_a.groups.add(Group.objects.get(name='Gestionnaire'))

        self.residence_a = Residence.objects.create(nom='Résidence A')
        self.residence_a.utilisateurs.add(self.gestionnaire_a)
        self.residence_b = Residence.objects.create(nom='Résidence B')  # gestionnaire_a n'y est pas rattaché

        self.prestataire = Prestataire.objects.create(nom='DMR')
        self.projet_a = Projet.objects.create(
            type='annuel', residence=self.residence_a, prestataire=self.prestataire,
            description='Contrat résidence A', date_debut=date.today(),
        )
        self.projet_b = Projet.objects.create(
            type='annuel', residence=self.residence_b, prestataire=self.prestataire,
            description='Contrat résidence B', date_debut=date.today(),
        )

    def test_gestionnaire_ne_voit_que_les_projets_de_sa_residence(self):
        self.client.force_authenticate(user=self.gestionnaire_a)
        response = self.client.get(reverse('projet-list'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [item['id'] for item in response.data]
        self.assertEqual(ids, [self.projet_a.id])

    def test_gestionnaire_ne_peut_pas_modifier_un_projet_dune_autre_residence(self):
        self.client.force_authenticate(user=self.gestionnaire_a)
        url = reverse('projet-detail', args=[self.projet_b.id])
        response = self.client.patch(url, {'description': 'Tentative de modification'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_gestionnaire_ne_voit_que_les_incidents_de_sa_residence(self):
        Incident.objects.create(
            titre='Incident A', description='...', residence=self.residence_a,
            projet=self.projet_a, createur=self.gestionnaire_a,
        )
        Incident.objects.create(
            titre='Incident B', description='...', residence=self.residence_b,
            projet=self.projet_b, createur=self.gestionnaire_a,
        )
        self.client.force_authenticate(user=self.gestionnaire_a)
        response = self.client.get(reverse('incident-list'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        titres = [item['titre'] for item in response.data]
        self.assertEqual(titres, ['Incident A'])


class MeEndpointTests(APITestCase):
    """/api/me/ : le frontend s'en sert pour savoir quels liens de navigation
    afficher — en particulier, un Prestataire ne peut pas lister /api/projets/
    (IsGestionnaireOrSyndic exclusif) donc n'a autrement aucun moyen de découvrir
    l'id de son propre projet pour créer un incident dessus."""

    def setUp(self):
        for name in ['CS', 'Gestionnaire', 'Syndic', 'Prestataire']:
            Group.objects.get_or_create(name=name)

        self.residence = Residence.objects.create(nom='Résidence Test')

        self.gestionnaire_user = User.objects.create_user(username='gestionnaire', password='x')
        self.gestionnaire_user.groups.add(Group.objects.get(name='Gestionnaire'))
        self.residence.utilisateurs.add(self.gestionnaire_user)

        self.dmr_user = User.objects.create_user(username='dmr', password='x')
        self.dmr_user.groups.add(Group.objects.get(name='Prestataire'))
        self.dmr = Prestataire.objects.create(nom='DMR', utilisateur=self.dmr_user)
        self.projet = Projet.objects.create(
            type='annuel', residence=self.residence, prestataire=self.dmr,
            description='Contrat DMR 2026', date_debut=date.today(),
        )

    def test_gestionnaire_voit_son_role_et_sa_residence(self):
        self.client.force_authenticate(user=self.gestionnaire_user)
        response = self.client.get(reverse('me'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['username'], 'gestionnaire')
        self.assertEqual(response.data['roles'], ['Gestionnaire'])
        self.assertEqual([r['id'] for r in response.data['residences']], [self.residence.id])
        self.assertIsNone(response.data['prestataire'])

    def test_prestataire_voit_ses_propres_projets(self):
        self.client.force_authenticate(user=self.dmr_user)
        response = self.client.get(reverse('me'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['prestataire']['nom'], 'DMR')
        self.assertEqual(
            [p['id'] for p in response.data['prestataire']['projets']],
            [self.projet.id],
        )

    def test_endpoint_requiert_authentification(self):
        response = self.client.get(reverse('me'))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class ActionCleanValidationTests(APITestCase):
    """Régression P1-1 : la règle XOR incident/projet vivait dans Action.clean(), mais
    ValidationError n'était même pas importé dans models.py et DRF n'appelle jamais
    Model.clean() tout seul — la règle n'était donc jamais appliquée en pratique.
    ActionSerializer.validate() doit désormais la faire respecter via l'API."""

    def setUp(self):
        for name in ['CS', 'Gestionnaire', 'Syndic', 'Prestataire']:
            Group.objects.get_or_create(name=name)

        self.gestionnaire_user = User.objects.create_user(username='gestionnaire', password='x')
        self.gestionnaire_user.groups.add(Group.objects.get(name='Gestionnaire'))

        self.residence = Residence.objects.create(nom='Résidence Test')
        self.residence.utilisateurs.add(self.gestionnaire_user)

        self.prestataire = Prestataire.objects.create(nom='DMR')
        self.projet = Projet.objects.create(
            type='annuel', residence=self.residence, prestataire=self.prestataire,
            description='Contrat DMR 2026', date_debut=date.today(),
        )
        self.incident = Incident.objects.create(
            titre='Tondeuse en panne', description='...', residence=self.residence,
            projet=self.projet, createur=self.gestionnaire_user,
        )

    def _create_action(self, **overrides):
        self.client.force_authenticate(user=self.gestionnaire_user)
        data = {
            'responsable': self.gestionnaire_user.id,
            'description': 'Vérifier l\'arrosage',
            'echeance': str(date.today()),
        }
        data.update(overrides)
        return self.client.post(reverse('action-list'), data, format='json')

    def test_action_sans_incident_ni_projet_est_rejetee(self):
        response = self._create_action()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_action_avec_incident_et_projet_est_rejetee(self):
        response = self._create_action(incident=self.incident.id, projet=self.projet.id)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_action_avec_seulement_projet_est_acceptee(self):
        response = self._create_action(projet=self.projet.id)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_action_avec_seulement_incident_est_acceptee(self):
        response = self._create_action(incident=self.incident.id)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)


class ProjetFilterTests(APITestCase):
    """Régression P1-8 : `filterset_fields` sur ProjetViewSet était silencieusement
    ignoré tant que django-filter n'était pas installé/déclaré — `?type=annuel` ne
    filtrait rien et renvoyait tous les projets visibles."""

    def setUp(self):
        for name in ['CS', 'Gestionnaire', 'Syndic', 'Prestataire']:
            Group.objects.get_or_create(name=name)

        self.gestionnaire_user = User.objects.create_user(username='gestionnaire', password='x')
        self.gestionnaire_user.groups.add(Group.objects.get(name='Gestionnaire'))

        self.residence = Residence.objects.create(nom='Résidence Test')
        self.residence.utilisateurs.add(self.gestionnaire_user)

        self.prestataire = Prestataire.objects.create(nom='DMR')
        self.projet_annuel = Projet.objects.create(
            type='annuel', residence=self.residence, prestataire=self.prestataire,
            description='Contrat annuel', date_debut=date.today(),
        )
        self.projet_ponctuel = Projet.objects.create(
            type='ponctuel', residence=self.residence, prestataire=self.prestataire,
            description='Intervention ponctuelle', date_debut=date.today(),
        )

    def test_filtre_par_type_ne_renvoie_que_le_type_demande(self):
        self.client.force_authenticate(user=self.gestionnaire_user)
        response = self.client.get(reverse('projet-list'), {'type': 'annuel'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [item['id'] for item in response.data]
        self.assertEqual(ids, [self.projet_annuel.id])


class PrestataireFixtureTests(APITestCase):
    """La fixture copro/fixtures/prestataires.json crée les 4 fiches réelles
    attendues par le cahier des charges (DMR/jardinage, DAMN/sécurité, MPRO/propreté,
    MBleu/piscines) — voir TODO.md §4."""

    fixtures = ['prestataires']

    def test_les_quatre_prestataires_reels_existent(self):
        noms_specialites = set(Prestataire.objects.values_list('nom', 'specialite'))
        self.assertEqual(noms_specialites, {
            ('DMR', 'Jardinage & espaces verts'),
            ('DAMN', 'Sécurité'),
            ('MPRO', 'Propreté'),
            ('MBleu', 'Piscines'),
        })
