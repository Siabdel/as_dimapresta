from django.db import models

# Create your models here.
from django.db import models
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError

User = get_user_model()

class Residence(models.Model):
    """Copropriété gérée par l'application. Un même Prestataire peut avoir des contrats
    (Projet) dans plusieurs résidences ; un utilisateur interne (Gestionnaire local,
    Syndic, membre du CS) est rattaché aux résidences qu'il gère via `utilisateurs`
    (M2M, pas un champ direct sur User : un compte Syndic peut couvrir plusieurs
    résidences, un Gestionnaire local n'en couvre en général qu'une seule)."""
    nom = models.CharField(max_length=150)
    adresse = models.CharField(max_length=255, blank=True)
    code_postal = models.CharField(max_length=10, blank=True)
    ville = models.CharField(max_length=100, blank=True)
    utilisateurs = models.ManyToManyField(User, related_name='residences', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nom

class Prestataire(models.Model):
    """Entité société (DMR, DAMN, MPRO, MBleu...), distincte du compte de connexion
    qu'un employé de cette société peut avoir. Voir cahier des charges §6 : la table
    doit rester générique pour permettre d'ajouter un 5e prestataire sans refonte."""
    nom = models.CharField(max_length=100)
    specialite = models.CharField(max_length=100, blank=True, help_text="ex: Jardinage & espaces verts")
    contact_email = models.EmailField(blank=True)
    contact_telephone = models.CharField(max_length=30, blank=True)
    utilisateur = models.OneToOneField(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='prestataire'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nom

class Projet(models.Model):
    TYPE_CHOICES = [
        ('annuel', 'Annuel'),
        ('ponctuel', 'Ponctuel'),
    ]
    type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    residence = models.ForeignKey(Residence, on_delete=models.PROTECT, related_name='projets')
    prestataire = models.ForeignKey(Prestataire, on_delete=models.SET_NULL, null=True, blank=True, related_name='projets')
    description = models.TextField()
    date_debut = models.DateField()
    date_fin = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.get_type_display()} - {self.description[:50]}"

class Incident(models.Model):
    PRIORITE_CHOICES = [
        ('basse', 'Basse'),
        ('moyenne', 'Moyenne'),
        ('haute', 'Haute'),
        ('critique', 'Critique'),
    ]
    STATUT_CHOICES = [
        ('ouvert', 'Ouvert'),
        ('en_cours', 'En cours'),
        ('resolu', 'Résolu'),
        ('ferme', 'Fermé'),
    ]
    titre = models.CharField(max_length=200)
    description = models.TextField()
    priorite = models.CharField(max_length=10, choices=PRIORITE_CHOICES, default='moyenne')
    statut = models.CharField(max_length=10, choices=STATUT_CHOICES, default='ouvert')
    # Toujours renseignée, y compris pour un incident indépendant (projet=None) : c'est
    # elle qui scope l'incident à une résidence, pas le projet (nullable). Quand un projet
    # est fourni, IncidentSerializer.validate() force residence = projet.residence.
    residence = models.ForeignKey(Residence, on_delete=models.PROTECT, related_name='incidents')
    projet = models.ForeignKey(Projet, on_delete=models.SET_NULL, null=True, blank=True, related_name='incidents')
    createur = models.ForeignKey(User, on_delete=models.CASCADE, related_name='incidents_crees')
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.titre

class Action(models.Model):
    STATUT_CHOICES = [
        ('a_faire', 'À faire'),
        ('en_cours', 'En cours'),
        ('termine', 'Terminé'),
    ]
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, null=True, blank=True, related_name='actions')
    projet = models.ForeignKey(Projet, on_delete=models.CASCADE, null=True, blank=True, related_name='actions')
    responsable = models.ForeignKey(User, on_delete=models.CASCADE, related_name='actions_responsables')
    description = models.TextField()
    echeance = models.DateField()
    statut = models.CharField(max_length=10, choices=STATUT_CHOICES, default='a_faire')
    validation_CS = models.BooleanField(default=False)
    date_validation = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        # Une action doit être liée soit à un incident, soit à un projet (pas les deux)
        if not (self.incident_id or self.projet_id):
            raise ValidationError("Une action doit être liée à un incident ou à un projet.")
        if self.incident_id and self.projet_id:
            raise ValidationError("Une action ne peut pas être liée à la fois à un incident et à un projet.")

class Releve(models.Model):
    TYPE_CHOICES = [
        ('regulier', 'Régulier'),
        ('ponctuel', 'Ponctuel'),
    ]
    projet = models.ForeignKey(Projet, on_delete=models.CASCADE, related_name='releves')
    type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    frequence = models.CharField(max_length=50, blank=True, help_text="ex: toutes les 2 semaines")  # pour régulier
    date = models.DateField()
    commentaire = models.TextField()
    saisie_par = models.ForeignKey(User, on_delete=models.CASCADE, related_name='releves_saisis')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date']

class PieceJointe(models.Model):
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    objet = GenericForeignKey('content_type', 'object_id')
    fichier = models.FileField(upload_to='uploads/%Y/%m/%d/')
    nom = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    uploaded_by = models.ForeignKey(User, on_delete=models.CASCADE)

    def __str__(self):
        return self.nom