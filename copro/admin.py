from django.contrib import admin

from .models import Action, Incident, PieceJointe, Prestataire, Projet, Releve, Residence


@admin.register(Residence)
class ResidenceAdmin(admin.ModelAdmin):
    list_display = ['nom', 'ville', 'created_at']
    search_fields = ['nom', 'ville']
    filter_horizontal = ['utilisateurs']


@admin.register(Prestataire)
class PrestataireAdmin(admin.ModelAdmin):
    list_display = ['nom', 'specialite', 'contact_email', 'utilisateur']
    search_fields = ['nom']


@admin.register(Projet)
class ProjetAdmin(admin.ModelAdmin):
    list_display = ['description', 'type', 'residence', 'prestataire', 'date_debut', 'date_fin']
    list_filter = ['type', 'residence', 'prestataire']
    search_fields = ['description']


@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = ['titre', 'statut', 'priorite', 'residence', 'projet', 'createur', 'date_creation']
    list_filter = ['statut', 'priorite', 'residence']
    search_fields = ['titre', 'description']


@admin.register(Action)
class ActionAdmin(admin.ModelAdmin):
    list_display = ['description', 'statut', 'echeance', 'responsable', 'validation_CS']
    list_filter = ['statut', 'validation_CS']
    search_fields = ['description']


@admin.register(Releve)
class ReleveAdmin(admin.ModelAdmin):
    list_display = ['projet', 'type', 'date', 'saisie_par']
    list_filter = ['type']


@admin.register(PieceJointe)
class PieceJointeAdmin(admin.ModelAdmin):
    list_display = ['nom', 'content_type', 'object_id', 'uploaded_by', 'uploaded_at']
