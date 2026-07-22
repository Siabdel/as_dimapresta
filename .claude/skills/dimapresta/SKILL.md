---
name: dimapresta
description: Patterns Django/DRF/Celery/permissions du projet as_dimapresta (suivi de copropriété — Projet/Incident/Action/Releve/PieceJointe, rôles Prestataire/Gestionnaire/CS/Syndic). À utiliser pour tout code backend (modèles, ViewSets, permissions, migrations, Celery) ou frontend Vue de ce dépôt.
---

# dimapresta — conventions du projet

Projet au jour 0 : squelette Django + une app métier (`copro`). Avant toute chose, lire
`HANDOFF.md` (état réel, ce qui bloque) et `RAPPORT_ETAT_DES_LIEUX.md` (bugs vérifiés,
fichier:ligne). Ce skill décrit les conventions à suivre, pas l'état constaté — les deux
documents ci-dessus font foi pour « est-ce que ça marche aujourd'hui ».

## Avant de coder

1. Vérifier dans `RAPPORT_ETAT_DES_LIEUX.md` si le fichier qu'on va toucher a un bug connu
   (import cassé, `elif` mort, champ non importé) — plusieurs existent déjà dans `copro/`.
2. `source /home/django/Depot/www/envDimaPrestaSuivi/bin/activate` avant tout `manage.py`.
3. Une seule app métier (`copro`) à ce stade — ne pas créer de nouvelle app Django tant que
   le besoin ne dépasse pas clairement le domaine "gestion de projet/incident/action" décrit
   dans `docs/`.
4. `python manage.py check` doit passer avant tout commit — corrigé le 2026-07-22
   (`ROOT_URLCONF`/`TEMPLATES` ajoutés à `settings.py`), il renvoie désormais 0 erreur.
   La base PostgreSQL `copropriete` est créée et migrée (peer auth via socket Unix,
   voir HANDOFF §5) — `migrate` fonctionne.
5. Toute la config (secrets, DB, Celery, fuseau horaire) passe par `django-environ` —
   éditer `.env` (jamais commité) pour changer une valeur en local, `.env.example` pour
   documenter une nouvelle clé attendue. Ne jamais coder une valeur en dur dans
   `settings.py` qui devrait varier par environnement (reproduirait le problème déjà
   corrigé une fois).

## Modèles — `copro/models.py`

- Statuts en `CharField(choices=[(valeur, label), ...])`, labels en français, pas de
  `TextChoices`/enum externe — rester cohérent avec `Incident.STATUT_CHOICES`,
  `Action.STATUT_CHOICES`, `Releve.TYPE_CHOICES` déjà en place.
- **Pièce jointe générique** : tout nouveau modèle attachable (Projet/Incident/Action) passe
  par `PieceJointe` (`content_type`/`object_id`/`GenericForeignKey`), jamais une FK
  `fichier` dédiée sur le modèle lui-même.
- **Exclusivité incident/projet sur `Action`** : la contrainte « lié à un incident OU un
  projet, pas les deux, pas ni l'un ni l'autre » vit dans `Action.clean()`. Deux points à
  respecter en l'écrivant ou en l'étendant :
  ```python
  from django.core.exceptions import ValidationError  # actuellement absent — à ajouter
  ```
  et l'appeler réellement depuis le serializer (`ActionSerializer.validate()`), pas
  seulement depuis `Model.clean()` — DRF ne déclenche jamais `full_clean()` tout seul.
- **`Prestataire` est un modèle dédié** (`nom`, `specialite`, `contact_email`,
  `contact_telephone`) depuis le 2026-07-22 — pas un champ ajouté sur `User`. Le lien
  compte↔société passe par `Prestataire.utilisateur` (`OneToOneField(User,
  related_name='prestataire')`) : côté `User`, on accède à sa fiche via `user.prestataire`
  (ou `getattr(user, 'prestataire', None)` pour ne pas lever d'exception si le compte n'est
  lié à aucune fiche — la relation inverse OneToOne se comporte comme `AttributeError`,
  donc `hasattr()`/`getattr(..., default)` marchent normalement). `Projet.prestataire`
  pointe vers `Prestataire`, pas vers `User`. Un compte = une seule fiche pour l'instant ;
  passer en `ManyToMany` seulement si plusieurs employés d'une même société doivent avoir
  des comptes séparés (migration non triviale une fois des comptes réels créés — trancher
  tôt si le besoin est confirmé).

## Permissions — `copro/permissions.py` + `get_queryset()`

Le rôle passe par les **groupes Django** (`user.groups.filter(name=...)`) : `'Prestataire'`,
`'Gestionnaire'`, `'Syndic'`, `'CS'`. Pattern à reproduire (`IncidentViewSet.get_queryset`) :

```python
def get_queryset(self):
    user = self.request.user
    qs = MonModele.objects.all()
    if user.groups.filter(name='Prestataire').exists():
        prestataire = getattr(user, 'prestataire', None)   # Prestataire lié au compte, pas `user` lui-même
        qs = qs.filter(projet__prestataire=prestataire) if prestataire else qs.none()
    elif user.groups.filter(name='CS').exists():
        pass  # lecture transverse
    elif user.groups.filter(name__in=['Gestionnaire', 'Syndic']).exists():
        pass  # accès complet
    else:
        qs = qs.none()
    return qs
```

⚠️ Filtrer par `qs.filter(projet__prestataire=user)` (l'objet `User` directement) est un
bug classique dans ce projet — `Projet.prestataire` est un FK vers `Prestataire`, pas vers
`User`. Toujours passer par `getattr(user, 'prestataire', None)` d'abord.

- `IsGestionnaireOrSyndic` → CRUD complet (Projets, Relevés).
- `IsCS` → création d'incident, validation d'action (`validation_CS`).
- **Combiner plusieurs rôles autorisés sur une même action** : utiliser la composition
  DRF native `(IsCS | IsGestionnaireOrSyndic)()` (les classes de permission supportent
  `|`/`&`/`~`), pas une liste `[IsCS(), IsGestionnaireOrSyndic()]` — une liste dans
  `get_permissions()` fait un **ET** (il faudrait être les deux rôles à la fois), pas un OU.
  C'est le fix appliqué à `ActionViewSet.get_permissions` pour la validation CS (CS,
  Gestionnaire et Syndic peuvent tous valider — cahier des charges §3).
- `IsPrestatairePropre` a été **supprimée** le 2026-07-22 (elle dupliquait exactement le
  pattern `get_queryset()` ci-dessus sans y ajouter de valeur — le queryset scopé s'applique
  déjà *avant* `check_object_permissions` dans `GenericAPIView.get_object()`). Ne pas la
  recréer par réflexe pour un besoin de scoping objet-par-objet : si un vrai besoin
  apparaît (un ViewSet dont `get_queryset()` seul ne suffit pas), écrire une permission
  consciente de `request.method` — ce que l'ancienne classe ne faisait pas, et c'est
  précisément ce qui manque pour combler le trou ci-dessous.
- **Trou de permission connu, non corrigé** : rien n'empêche aujourd'hui un Prestataire de
  `PATCH`/`DELETE` un incident de son propre projet (`IncidentViewSet`), alors que le
  cahier des charges §3 dit « Modifier incident (créé par gest.) : NON » pour ce rôle. Seul
  `IsAuthenticated` + le scoping du queryset s'appliquent. À corriger avec une permission ou
  un `get_permissions()` qui autorise l'écriture aux seuls CS/Gestionnaire/Syndic.
- **Création d'incident par un Prestataire** (`IncidentViewSet.perform_create`) : un
  Prestataire peut créer un incident, mais seulement si le `projet` fourni lui appartient
  (`projet.prestataire_id == user.prestataire.id`) — pas en indépendant (`projet` absent),
  pas sur le projet d'un autre prestataire. C'est la lecture retenue de « OUI (sur ses
  tickets) » dans le cahier des charges §3. En cas de doute sur une nouvelle règle touchant
  ce rôle, relire ce commentaire avant de la modifier.
- **`get_permissions()` variable par action** (voir `ActionViewSet`) : attention à l'ordre —
  un `elif self.action == 'partial_update'` placé après un `if self.action in [...,
  'partial_update', ...]` ne se déclenchera jamais. Toujours tester la condition la plus
  spécifique en premier.
- Avant d'ajouter/modifier une règle, comparer avec la table de permissions dans
  `docs/📋 CAHIER DES CHARGES (V2 – validé).md` §3. Si le code s'en écarte, le signaler au
  lieu de trancher silencieusement — c'est exactement ce qui s'est passé pour la création
  d'incident par un Prestataire, corrigé depuis.

## DRF — ViewSets

- Un `ModelViewSet` par modèle (`copro/views.py`). Dès qu'un rôle est cloisonné, le filtrage
  réel passe par `get_queryset()` — mais **garder aussi un attribut `queryset = Model.objects.all()`**
  sur la classe : le router DRF (`DefaultRouter.register()`) en a besoin pour déduire le
  `basename` quand il n'est pas passé explicitement, et son absence ne se révèle qu'à l'import
  réel du router (`AssertionError` déjà rencontrée sur `IncidentViewSet`/`ActionViewSet`,
  invisible tant que `copro.urls` n'était pas monté). L'attribut de classe ne sert qu'à
  l'introspection ; `get_queryset()` reste seul responsable du filtrage à l'exécution.
- `perform_create`/`perform_update` pour toute logique liée à l'utilisateur courant
  (`serializer.save(createur=self.request.user)`), jamais dans le serializer lui-même.
- Router central : `copro/urls.py` (`DefaultRouter`) → à inclure sous `/api/` depuis
  `as_dimapresta/urls.py` (`path('api/', include('copro.urls'))`) — vérifier que c'est bien
  fait avant de supposer qu'un endpoint est joignable.
- `filterset_fields` (DRF) exige le paquet `django-filter` **et** `DjangoFilterBackend`
  déclaré — ni l'un ni l'autre n'est présent aujourd'hui (voir rapport P1-8) : ne pas
  supposer qu'un filtre déclaré ainsi fonctionne sans vérifier `pip freeze` d'abord.

## Celery — `copro/tasks.py`

- Tâches avec `@shared_task`, import tardif des modèles (`from .models import Incident`
  à l'intérieur ou en tête de `tasks.py`, jamais d'import circulaire avec `apps.py`).
- `generate_incident_report_pdf` est la seule tâche existante — génère un PDF `reportlab`
  en mémoire mais ne le persiste pas. Avant d'ajouter une tâche qui produit un fichier :
  décider s'il devient un `PieceJointe` (cohérent avec le pattern générique existant) ou
  s'il est simplement joint à un e-mail — ne pas renvoyer d'octets bruts comme résultat de
  tâche Celery (sérialisés dans le result backend Redis) sauf besoin explicite.
- `django-celery-beat` est installé mais pas dans `INSTALLED_APPS` — l'ajouter avant
  d'écrire la moindre tâche planifiée (relance, rappel d'échéance).

## Frontend Vue — `copro/frontend/` (projet Vite réel depuis le 2026-07-22)

```bash
cd copro/frontend
npm run dev     # http://localhost:5173, proxy /api → http://localhost:8000
npm run build   # → copro/static/copro/dist/
```

- Un seul écran existe (`src/components/Dashboard.vue`). Nouvelle vue → nouveau composant
  dans `src/components/` ; ajouter `vue-router` dès qu'il y en a un deuxième (pas encore
  fait, un seul écran ne le justifie pas).
- Style à conserver : Composition API (`<script setup>`), un store Pinia par ressource API
  (`src/stores/incidentStore.js` : `fetchIncidents`/`createIncident`, pattern à reproduire
  pour Projet/Action/Releve), axios en chemin relatif (`/api/...` — marche en dev via le
  proxy Vite et en prod car la SPA est servie par Django sur le même host ; ne jamais coder
  une URL absolue en dur), Bootstrap 5 pour les classes (`container`/`row`/`card`), CSS
  importé une fois dans `main.js`.
- **Pas de gestion de token JWT côté axios** — les appels à un endpoint protégé
  échoueront en 401 tant qu'un intercepteur (+ refresh) n'est pas ajouté, ce qui suppose que
  les routes JWT existent d'abord côté backend (`TODO.md` §5).
- Composant appelant le store : toujours déclencher le fetch dans `onMounted()` — piège
  déjà rencontré (`Dashboard.vue` calculait `ouvertCount` à partir de `store.incidents`
  sans jamais appeler `fetchIncidents()`, le tableau de bord restait à 0 indéfiniment).

## Avant tout commit

```bash
source /home/django/Depot/www/envDimaPrestaSuivi/bin/activate
python manage.py check
python manage.py test copro
```

`copro/tests.py` a 14 tests (validation CS, modèle `Prestataire`, création d'incident par un
Prestataire) — rien encore sur `Releve`/`PieceJointe`/l'upload générique/`ProjetViewSet` en
général. Tout nouveau code métier arrive avec ses tests (statut HTTP par rôle, scoping du
queryset, validations rejetées).
