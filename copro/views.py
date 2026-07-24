
from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied
from rest_framework.views import APIView
from django.db import models
from django.utils import timezone
from django.contrib.contenttypes.models import ContentType
from .models import Projet, Incident, Action, Releve, PieceJointe
from .serializers import *
from .permissions import IsGestionnaireOrSyndic, IsCS

class MeView(APIView):
    """Profil du compte connecté : rôles + résidences rattachées, utilisé par le
    frontend pour savoir quels liens de navigation afficher — aucun endpoint
    /api/projets/ n'est accessible à CS ni Prestataire (IsGestionnaireOrSyndic
    exclusif, voir ProjetViewSet), donc un Prestataire n'a autrement aucun moyen de
    découvrir l'id de son propre projet pour créer un incident dessus. `projets`
    ci-dessous ne contourne pas cette règle : il n'expose que les projets du
    prestataire *du compte connecté lui-même*, jamais une liste générale."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        data = {
            'id': user.id,
            'username': user.username,
            'roles': list(user.groups.values_list('name', flat=True)),
            'residences': list(user.residences.values('id', 'nom')) if hasattr(user, 'residences') else [],
            'prestataire': None,
        }
        prestataire = getattr(user, 'prestataire', None)
        if prestataire is not None:
            data['prestataire'] = {
                'id': prestataire.id,
                'nom': prestataire.nom,
                'projets': list(prestataire.projets.values('id', 'description')),
            }
        return Response(data)

class ProjetViewSet(viewsets.ModelViewSet):
    queryset = Projet.objects.all()
    serializer_class = ProjetSerializer
    permission_classes = [IsGestionnaireOrSyndic]
    filterset_fields = ['type', 'prestataire', 'residence']
    search_fields = ['description']

    def get_queryset(self):
        # Sans ce filtre, un Gestionnaire/Syndic rattaché à une résidence verrait (et
        # pourrait modifier) les projets de toutes les autres résidences — la seule
        # protection avant l'introduction du modèle Residence était qu'il n'en existait
        # qu'une seule.
        return Projet.objects.filter(residence__in=self.request.user.residences.all())

class IncidentViewSet(viewsets.ModelViewSet):
    queryset = Incident.objects.all()
    serializer_class = IncidentSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        # Cahier des charges §3 : "Modifier incident : NON" pour Prestataire ET CS —
        # get_queryset() ne scope que la visibilité en lecture, pas l'écriture. Sans ceci,
        # un Prestataire ou un CS pouvait PATCH/DELETE un incident visible dans son queryset
        # (faille corrigée le 2026-07-22, voir RAPPORT_ANALYSE_CRITIQUE_V2.md #2).
        if self.action in ['update', 'partial_update', 'destroy']:
            return [IsGestionnaireOrSyndic()]
        return super().get_permissions()

    def get_queryset(self):
        user = self.request.user
        qs = Incident.objects.all()
        if user.groups.filter(name='Prestataire').exists():
            prestataire = getattr(user, 'prestataire', None)
            qs = qs.filter(projet__prestataire=prestataire) if prestataire else qs.none()
        elif user.groups.filter(name__in=['CS', 'Gestionnaire', 'Syndic']).exists():
            # Un Prestataire est scopé par la propriété de ses projets (au-dessus), qui
            # implique déjà sa/ses résidence(s) — mais un rôle interne (CS/Gestionnaire/
            # Syndic) doit être explicitement rattaché à une résidence via
            # Residence.utilisateurs pour la voir : "CS voit tout" ne veut pas dire "tout,
            # toutes résidences confondues".
            qs = qs.filter(residence__in=user.residences.all())
        else:
            qs = qs.none()
        return qs

    def perform_create(self, serializer):
        user = self.request.user
        is_staff_role = user.groups.filter(name__in=['CS', 'Gestionnaire', 'Syndic']).exists()
        is_prestataire = user.groups.filter(name='Prestataire').exists()
        if not (is_staff_role or is_prestataire):
            raise PermissionDenied("Vous n'êtes pas autorisé à créer un incident.")
        if is_prestataire and not is_staff_role:
            # Cahier des charges §3 : un Prestataire peut créer un incident, mais
            # seulement sur ses propres tickets (son propre projet), pas sur celui
            # d'un autre prestataire ni en incident indépendant.
            projet = serializer.validated_data.get('projet')
            prestataire = getattr(user, 'prestataire', None)
            if not projet or not prestataire or projet.prestataire_id != prestataire.id:
                raise PermissionDenied(
                    "Un prestataire ne peut créer un incident que sur l'un de ses propres projets."
                )
        if is_staff_role:
            # IncidentSerializer.validate() a déjà dérivé `residence` depuis `projet` s'il
            # est fourni — ici on vérifie juste que la résidence ciblée (directe ou via
            # projet) fait partie de celles gérées par cet utilisateur.
            residence = serializer.validated_data.get('residence')
            if not residence or not user.residences.filter(pk=residence.pk).exists():
                raise PermissionDenied("Vous n'êtes pas rattaché à cette résidence.")
        serializer.save(createur=user)

class ActionViewSet(viewsets.ModelViewSet):
    queryset = Action.objects.all()
    serializer_class = ActionSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        # update/partial_update/destroy génériques restent réservés à Gestionnaire/Syndic,
        # sans exception : la validation par CS ne passe plus que par l'action dédiée
        # `valider` ci-dessous (composition de permission via `permission_classes=` du
        # décorateur @action), ce qui empêche un CS de faire passer d'autres champs en
        # même temps que validation_CS dans un PATCH générique (faille corrigée le
        # 2026-07-22, voir RAPPORT_ANALYSE_CRITIQUE_V2.md #1).
        if self.action in ['update', 'partial_update', 'destroy']:
            return [IsGestionnaireOrSyndic()]
        return super().get_permissions()

    def get_serializer_class(self):
        if self.action == 'valider':
            return ActionValidationSerializer
        return ActionSerializer

    def get_queryset(self):
        user = self.request.user
        qs = Action.objects.all()
        if user.groups.filter(name='Prestataire').exists():
            prestataire = getattr(user, 'prestataire', None)
            if not prestataire:
                return qs.none()
            qs = qs.filter(
                models.Q(incident__projet__prestataire=prestataire) |
                models.Q(projet__prestataire=prestataire)
            )
        elif user.groups.filter(name__in=['CS', 'Gestionnaire', 'Syndic']).exists():
            residences = user.residences.all()
            qs = qs.filter(
                models.Q(incident__residence__in=residences) |
                models.Q(projet__residence__in=residences)
            )
        else:
            qs = qs.none()
        return qs

    @action(detail=True, methods=['patch'], url_path='valider',
            permission_classes=[IsCS | IsGestionnaireOrSyndic])
    def valider(self, request, pk=None):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        validation_CS = serializer.validated_data.get('validation_CS', True)
        serializer.save(date_validation=timezone.now() if validation_CS else None)
        return Response(ActionSerializer(instance).data)

class ReleveViewSet(viewsets.ModelViewSet):
    queryset = Releve.objects.all()
    serializer_class = ReleveSerializer
    permission_classes = [IsGestionnaireOrSyndic]  # seul gestionnaire/syndic saisit

    def get_queryset(self):
        return Releve.objects.filter(projet__residence__in=self.request.user.residences.all())

class PieceJointeViewSet(viewsets.ModelViewSet):
    queryset = PieceJointe.objects.all()
    serializer_class = PieceJointeSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        serializer.save(uploaded_by=self.request.user)

# Vue dédiée à l'upload générique (alternative plus souple)
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.views import APIView

class GenericUploadView(APIView):
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        content_type_name = request.data.get('content_type')
        object_id = request.data.get('object_id')
        file_obj = request.data.get('fichier')

        if not all([content_type_name, object_id, file_obj]):
            return Response({'error': 'content_type, object_id et fichier sont requis'}, status=400)

        try:
            ct = ContentType.objects.get(app_label='copro', model=content_type_name.lower())
        except ContentType.DoesNotExist:
            return Response({'error': 'Type d\'objet invalide'}, status=400)

        try:
            obj = ct.get_object_for_this_type(pk=object_id)
        except:
            return Response({'error': 'Objet non trouvé'}, status=404)

        piece = PieceJointe(
            content_type=ct,
            object_id=object_id,
            fichier=file_obj,
            nom=file_obj.name,
            uploaded_by=request.user
        )
        piece.save()
        return Response(PieceJointeSerializer(piece).data, status=201)