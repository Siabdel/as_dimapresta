from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from .models import Projet, Incident, Action, Releve, PieceJointe, Residence

class ProjetSerializer(serializers.ModelSerializer):
    class Meta:
        model = Projet
        fields = '__all__'
        read_only_fields = ['created_at']

class IncidentSerializer(serializers.ModelSerializer):
    createur = serializers.PrimaryKeyRelatedField(read_only=True, default=serializers.CurrentUserDefault())
    # Pas `required=True` ici : un incident rattaché à un projet hérite de la résidence de
    # ce projet (voir validate() ci-dessous), donc le client n'a pas à la fournir dans ce
    # cas. C'est validate() — pas ce champ — qui impose `residence` pour un incident
    # indépendant (sans projet).
    residence = serializers.PrimaryKeyRelatedField(queryset=Residence.objects.all(), required=False)

    class Meta:
        model = Incident
        fields = '__all__'
        read_only_fields = ['date_creation', 'date_modification']

    def validate(self, attrs):
        projet = attrs.get('projet', getattr(self.instance, 'projet', None))
        if projet is not None:
            # La résidence envoyée par le client (s'il en envoie une) est ignorée : un
            # incident ne peut jamais se retrouver dans une résidence différente de celle
            # de son propre projet.
            attrs['residence'] = projet.residence
        elif not attrs.get('residence') and not getattr(self.instance, 'residence_id', None):
            raise serializers.ValidationError(
                {'residence': "Requis pour un incident indépendant (sans projet)."}
            )
        return attrs

class ActionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Action
        fields = '__all__'
        # validation_CS ne se modifie plus que via ActionViewSet.valider() (voir
        # ActionValidationSerializer) — sinon un PATCH générique peut faire passer
        # d'autres champs en même temps que la validation (faille corrigée le 2026-07-22,
        # voir RAPPORT_ANALYSE_CRITIQUE_V2.md #1).
        read_only_fields = ['created_at', 'date_validation', 'validation_CS']

    def validate(self, attrs):
        # DRF n'appelle jamais Model.clean() tout seul (P1-1) : on le fait explicitement
        # ici pour que la règle XOR incident/projet (Action.clean()) soit vraiment
        # appliquée, y compris sur un PATCH partiel où l'un des deux champs vient de
        # l'instance existante plutôt que du body.
        incident = attrs.get('incident', getattr(self.instance, 'incident', None))
        projet = attrs.get('projet', getattr(self.instance, 'projet', None))
        try:
            Action(incident=incident, projet=projet).clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'non_field_errors': exc.messages})
        return attrs


class ActionValidationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Action
        fields = ['id', 'validation_CS', 'date_validation']
        read_only_fields = ['date_validation']

class ReleveSerializer(serializers.ModelSerializer):
    saisie_par = serializers.PrimaryKeyRelatedField(read_only=True, default=serializers.CurrentUserDefault())
    class Meta:
        model = Releve
        fields = '__all__'
        read_only_fields = ['created_at']

class PieceJointeSerializer(serializers.ModelSerializer):
    uploaded_by = serializers.PrimaryKeyRelatedField(read_only=True, default=serializers.CurrentUserDefault())
    class Meta:
        model = PieceJointe
        fields = '__all__'
        read_only_fields = ['uploaded_at']