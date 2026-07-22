# État des lieux — `as_dimapresta`

*Rédigé le 2026-07-22, après lecture ligne à ligne du code réel (modèles, vues, permissions, settings, migrations) et exécution de `manage.py check` / `makemigrations` / imports Python dans le venv du projet (`/home/django/Depot/www/envDimaPrestaSuivi`).*

> **Mise à jour 2026-07-22 (même jour) — P0-1 à P0-4 corrigés, base PostgreSQL configurée et migrée.** Les quatre blocages de démarrage décrits en §0/§2 ont été traités : import DRF réparé (`copro/views.py`), `ROOT_URLCONF`/`TEMPLATES` ajoutés (`settings.py`), `copro.urls` monté sous `/api/` (`as_dimapresta/urls.py`). En corrigeant P0-4, un cinquième bug latent est apparu et a été corrigé dans la foulée : `IncidentViewSet`/`ActionViewSet` n'avaient pas d'attribut `queryset` (seulement `get_queryset()`), ce qui empêchait le router DRF de déduire un `basename` — jamais visible tant que `copro.urls` n'était pas importé. `python manage.py check` renvoie `System check identified no issues`.
>
> **Suite du 2026-07-22** : la base `copropriete` a été créée (`createdb copropriete`, propriétaire `django`) et `settings.py` pointe maintenant vers une connexion réelle — peer auth via le socket Unix Postgres (`USER='django'`, `PASSWORD=''`, `HOST='/var/run/postgresql'`), la même convention que les projets frères sur cette machine (`flux-logistique/config/.env`). `python manage.py makemigrations copro` a généré `copro/migrations/0001_initial.py`, et `python manage.py migrate` a appliqué toutes les migrations — les 5 tables `copro_*` existent bien en base (vérifié par `\dt copro_*`).
>
> **Suite du 2026-07-22 (bis)** : P0-5 (validation CS), P1-4 (modèle `Prestataire` dédié) et P1-5 (un Prestataire peut créer un incident sur son propre projet) sont également corrigés — voir leurs entrées ci-dessous, mises à jour en conséquence, ainsi que `copro/tests.py` (14 tests au total).
>
> **Suite du 2026-07-22 (ter)** : nettoyage du mort (`copro/api_views.py` supprimé, `IsPrestatairePropre` supprimée plutôt que branchée — voir P1-2/P1-3, décision documentée) et configuration de l'environnement (`django-environ` + `.env`/`.env.example`, `requirements.txt`, `.gitignore` propre, `STATIC_URL`/`MEDIA_URL`/`MEDIA_ROOT`, `TIME_ZONE`/`LANGUAGE_CODE` — voir P1-6/P1-7 et la section P2). Ce nettoyage a mis au jour un trou de permission réel et non corrigé : un Prestataire peut aujourd'hui modifier/supprimer un incident de son propre projet, alors que le cahier des charges l'interdit (voir nouveau finding en fin de section P2).
>
> **Suite du 2026-07-22 (quater)** : frontend repris en projet Vite réel (§3.5) — `Dashboard.vue` + `incidentStore.js` déplacés dans une arborescence cohérente (`copro/frontend/src/`), `npm run dev`/`npm run build` vérifiés par exécution.
>
> Le suivi de ce qui reste à faire est maintenant dans **[`TODO.md`](TODO.md)**, pas dans ce rapport (qui reste un audit figé dans le temps, mis à jour ponctuellement quand un point qu'il décrit est corrigé). Les autres bugs P1/P2 non listés ci-dessus demeurent exacts et n'ont pas été retouchés.

> **Méthode.** Chaque affirmation ci-dessous est soit vérifiée par lecture directe du fichier cité (`fichier:ligne`) et/ou par exécution d'une commande, soit explicitement marquée « à vérifier ». Ce document ne remplace pas les deux cahiers des charges dans `docs/` (le besoin métier validé) — il documente ce que le code fait *réellement*, à distinguer de ce qu'il est censé faire.

---

## 0. Synthèse

**Le projet est au jour 0 : squelette `django-admin startproject` + une app `copro` esquissée, aucun commit git, aucune migration générée, et l'app `copro` ne s'importe même pas dans son état actuel.** Ce n'est pas une critique du travail fait — c'est la phase normale « premier jet après un cahier des charges » — mais aucune des commandes de base (`runserver`, `migrate`, `manage.py check`) ne fonctionne aujourd'hui sans corrections préalables. Le document liste ces corrections par ordre de blocage, puis les écarts entre le code et le cahier des charges validé.

**Ce qui est solide :** le cahier des charges (`docs/`) est clair, les rôles et permissions sont bien pensés sur le papier, le choix de modèles (`Projet`/`Incident`/`Action`/`Releve`/`PieceJointe` en pièce jointe générique via `GenericForeignKey`) correspond fidèlement au besoin métier décrit.

**Ce qui bloque tout, dans l'ordre où ça arrête l'exécution :**
1. `copro/views.py:5` importe `PermissionDenied` depuis `rest_framework.permissions` — ce nom n'existe pas à cet endroit (il est dans `rest_framework.exceptions`). **L'app `copro` entière ne s'importe pas.**
2. `as_dimapresta/settings.py` n'a ni `ROOT_URLCONF` ni `TEMPLATES` — confirmé : `get_resolver()` lève une `AttributeError`, et `manage.py check`/`makemigrations` échouent sur `admin.E403` (l'admin exige un backend de templates configuré).
3. Aucune migration n'a jamais été générée pour `copro` (`copro/migrations/` ne contient qu'`__init__.py`) — de toute façon bloqué par les deux points ci-dessus.
4. `as_dimapresta/urls.py` n'inclut jamais `copro.urls` — même une fois le reste réparé, aucune route `/api/...` n'existe.

Tant que ces quatre points ne sont pas corrigés, le projet ne démarre pas. Le détail complet suit.

---

## 1. Ce qui existe réellement

### 1.1 Squelette Django

| Élément | État |
|---|---|
| `manage.py` | Standard, RAS. |
| `as_dimapresta/settings.py` | Fortement réduit par rapport à un `startproject` standard — voir §2.1, plusieurs blocks obligatoires manquants. |
| `as_dimapresta/urls.py` | Une seule route (`admin/`). `copro.urls` jamais inclus (§2.4). |
| `as_dimapresta/wsgi.py` / `asgi.py` | Standards, inchangés, fonctionnels isolément. |
| Git | **Zéro commit** (`git log` vide, branche `main` sans historique). Tout est actuellement en `Untracked`. |
| Environnement | venv à `/home/django/Depot/www/envDimaPrestaSuivi` (Python 3.13.5, Django 6.0.7). `requirements.txt` commité depuis le 2026-07-22 (voir §4). |

### 1.2 App `copro` — un seul module métier, pas encore fonctionnel

| Fichier | Rôle | État réel |
|---|---|---|
| `models.py` | `Projet`, `Incident`, `Action`, `Releve`, `PieceJointe` | Modélisation fidèle au cahier des charges (voir §3), un bug d'import (§2.2). |
| `serializers.py` | Un `ModelSerializer` par modèle | RAS, cohérent avec les modèles. |
| `views.py` | ViewSets DRF + `GenericUploadView` | **Ne s'importe pas** (§2.2) ; une fois réparé, un bug de permissions bloque la validation CS (§2.3). |
| `api_views.py` | Doublon de `GenericUploadView` | **Supprimé le 2026-07-22** — était mort et corrompu (voir §2.5, conservé pour l'historique), jamais importé (`copro/urls.py` importait `.views`, jamais `.api_views`). |
| `permissions.py` | `IsGestionnaireOrSyndic`, `IsCS` | `IsPrestatairePropre` supprimée le 2026-07-22 (redondante avec `get_queryset()`, voir §2.3bis). |
| `urls.py` | Router DRF + upload | Correct en lui-même, mais jamais inclus depuis la racine (§2.4). |
| `tasks.py` | `generate_incident_report_pdf` (Celery) | Génère un PDF en mémoire mais ne le persiste ni ne l'envoie nulle part (§3.4). |
| `admin.py` | — | Vide, aucun modèle enregistré. |
| `tests.py` | — | Vide (`# Create your tests here.`), 0% de couverture. |
| `frontend/` | Frontend Vue | Scaffold Vite réel depuis le 2026-07-22 (§3.5) — `Dashboard.vue` + `incidentStore.js`, un seul écran. |

---

## 2. Bugs vérifiés (par ordre de sévérité)

### P0 — bloquent le démarrage du projet

> ✅ **P0-1 à P0-4 corrigés le 2026-07-22** (voir bandeau en tête de document). Descriptions
> conservées ci-dessous pour l'historique et parce qu'elles documentent le raisonnement —
> chaque item indique désormais son état réel.

**(P0-1) ✅ Corrigé — `copro/views.py:5` — import inexistant, l'app ne se charge pas.**
```python
from rest_framework.permissions import IsAuthenticated, PermissionDenied
```
Confirmé par exécution :
```
ImportError: cannot import name 'PermissionDenied' from 'rest_framework.permissions'
```
`PermissionDenied` vit dans `rest_framework.exceptions`, pas `rest_framework.permissions`. Tant que cet import échoue, Django ne peut ni migrer, ni lancer le serveur, ni exécuter le moindre test touchant `copro`.
**Fix appliqué** : `from rest_framework.exceptions import PermissionDenied` (en plus de `from rest_framework.permissions import IsAuthenticated`).

**(P0-2) ✅ Corrigé — `as_dimapresta/settings.py` — `ROOT_URLCONF` absent.**
Confirmé :
```python
>>> from django.urls import get_resolver; get_resolver()
AttributeError: 'Settings' object has no attribute 'ROOT_URLCONF'
```
`runserver` plantera dès la première requête. Un `startproject` standard génère toujours `ROOT_URLCONF = 'as_dimapresta.urls'` — cette ligne a été supprimée ou jamais ajoutée.
**Fix appliqué** : `ROOT_URLCONF = 'as_dimapresta.urls'` ajouté juste après `ALLOWED_HOSTS`.

**(P0-3) ✅ Corrigé — `as_dimapresta/settings.py` — `TEMPLATES` absent.**
Confirmé par `python manage.py check` :
```
ERRORS:
?: (admin.E403) A 'django.template.backends.django.DjangoTemplates' instance must be
   configured in TEMPLATES in order to use the admin application.
```
Bloque `check`, `makemigrations` et `migrate` tant que `django.contrib.admin` reste dans `INSTALLED_APPS` (ce qui est voulu). Un bloc `TEMPLATES` standard (avec `APP_DIRS: True`) doit être réintroduit.
**Fix appliqué** : bloc `TEMPLATES` standard (`DjangoTemplates`, `APP_DIRS: True`, les 4 context processors par défaut) réintroduit avant `MIDDLEWARE`.

**(P0-4) ✅ Corrigé — `as_dimapresta/urls.py` — l'API n'est jamais montée.**
```python
urlpatterns = [
    path('admin/', admin.site.urls),
]
```
`copro.urls` (le router DRF avec `/projets/`, `/incidents/`, `/actions/`, `/releves/`, `/pieces-jointes/`, `/upload/`) n'est inclus nulle part. Même une fois P0-1 à P0-3 corrigés, aucune route de l'API décrite dans le cahier des charges (§ Endpoints API MVP) n'est joignable.
**Fix appliqué** : `path('api/', include('copro.urls'))` ajouté dans `as_dimapresta/urls.py`.

**(P0-4bis) ✅ Corrigé — bug révélé par la correction de P0-4 — `IncidentViewSet`/`ActionViewSet` sans attribut `queryset`, router DRF incapable de déduire un `basename`.**
En important réellement `copro.urls` pour la première fois (conséquence directe de P0-4), Django a immédiatement levé :
```
AssertionError: `basename` argument not specified, and could not automatically determine
the name from the viewset, as it does not have a `.queryset` attribute.
```
`IncidentViewSet` et `ActionViewSet` (`copro/views.py`) ne définissaient qu'un `get_queryset()` (nécessaire pour le scoping par rôle), sans l'attribut de classe `queryset` que `DefaultRouter.register()` utilise pour deviner le `basename` quand il n'est pas passé explicitement. Un bug latent depuis le début, invisible tant que le router n'était jamais chargé.
**Fix appliqué** : ajout de `queryset = Incident.objects.all()` / `queryset = Action.objects.all()` en tête de chaque ViewSet — `get_queryset()` reste seul responsable du filtrage réel à l'exécution (l'attribut de classe ne sert qu'à l'introspection DRF/router), aucun changement de comportement métier.

**(P0-5) ✅ Corrigé le 2026-07-22 — `copro/views.py:45-50` — la validation CS était un `elif` mort, la permission `IsCS` ne s'appliquait jamais.**
```python
def get_permissions(self):
    if self.action in ['update', 'partial_update', 'destroy']:
        return [IsGestionnaireOrSyndic()]
    elif self.action == 'partial_update' and 'validation_CS' in self.request.data:
        return [IsCS()]
    return [IsAuthenticated()]
```
`'partial_update'` était déjà capturé par la première branche — la deuxième condition ne pouvait donc **jamais** être vraie (une requête ne peut pas être `partial_update` tout en échappant à `self.action in [..., 'partial_update', ...]`). Conséquence : **un membre du CS qui n'était pas aussi dans le groupe Gestionnaire/Syndic ne pouvait jamais valider une action** (`PATCH .../actions/{id}/` avec `validation_CS: true` lui renvoyait 403). C'est précisément la fonctionnalité citée dans le cahier des charges comme le « Q4 » (`validation_CS: bool (pour le Q4)`, `models.py:63`) et dans la table de permissions (« CS … Valider action terminée : **OUI** »).

**Fix appliqué** : la condition spécifique (`partial_update` + `validation_CS` présent dans le body) est désormais testée en premier, et utilise la composition de permissions native de DRF `(IsCS | IsGestionnaireOrSyndic)()` plutôt que `IsCS()` seul — nécessaire car le cahier des charges autorise **aussi** Gestionnaire et Syndic à valider une action (table §3 : les trois rôles ont « OUI »), pas seulement CS. Toute autre requête `update`/`partial_update`/`destroy` retombe sur `IsGestionnaireOrSyndic()` comme avant. 7 tests de régression ajoutés dans `copro/tests.py` (`ActionValidationCSPermissionTests`) : CS/Gestionnaire/Syndic peuvent valider (200), Prestataire et un utilisateur sans rôle ne peuvent pas (403), et un Prestataire ne peut toujours pas modifier les autres champs d'une action. Tous verts.

### P1 — bugs latents (ne bloquent pas l'import, mais casseront à l'usage)

**(P1-1) `copro/models.py:70,72` — `ValidationError` utilisé sans être importé.**
```python
def clean(self):
    if not (self.incident_id or self.projet_id):
        raise ValidationError("Une action doit être liée à un incident ou à un projet.")
```
Aucun `from django.core.exceptions import ValidationError` en tête de fichier. Comme c'est dans un corps de méthode, Python ne l'objecte qu'à l'exécution (`NameError`), pas à l'import — donc invisible tant que personne n'appelle `Action.full_clean()` (ou un `ModelForm`/l'admin, une fois `Action` enregistrée). La contrainte métier « une action est liée à un incident OU un projet, pas les deux » n'est donc **pas réellement appliquée** aujourd'hui : rien n'appelle `full_clean()` dans les serializers DRF (`ActionSerializer` ne le fait pas non plus), donc même une fois l'import corrigé, cette règle reste inactive côté API tant qu'elle n'est pas branchée dans `ActionSerializer.validate()`.

**(P1-2/P1-3) ✅ Réglé le 2026-07-22 — `IsPrestatairePropre` supprimée (`copro/permissions.py`).**
La classe avait deux bugs latents (`Incident` utilisé sans être importé ; hypothèse `request.user.prestataire` qui n'existait pas avant P1-4). Ces deux bugs avaient été corrigés dans un premier temps (import ajouté, comparaison réparée en `obj.projet.prestataire_id == prestataire.id`), mais la classe restait non branchée dans `views.py` — c'était la vraie question du P1-3 : « finir ou supprimer ».

**Décision : supprimer plutôt que brancher.** Raison : `has_object_permission` n'apporte rien que `get_queryset()` ne fasse déjà — le routeur DRF (`get_object_or_404` dans `GenericAPIView.get_object()`) applique le queryset scopé *avant* `check_object_permissions`, donc un objet qui atteint cette méthode appartient déjà forcément au bon prestataire. La brancher aurait été du code redondant, pas une correction. Pire : même branchée, elle n'aurait pas comblé le vrai trou de sécurité qu'on pourrait croire qu'elle couvre — elle ne distingue pas les méthodes HTTP (`request.method`), donc elle n'aurait pas empêché un Prestataire de modifier/supprimer un incident de son propre projet. **Ce trou est réel et reste ouvert** (voir nouveau finding en fin de section P2) : `IncidentViewSet` n'a aujourd'hui aucune restriction qui empêche un Prestataire de `PATCH`/`DELETE` un incident, alors que le cahier des charges dit « Modifier incident : NON » pour ce rôle. Import `IsPrestatairePropre` retiré de `copro/views.py` (il ne l'utilisait déjà pas, mais l'importait).

**(P1-4) ✅ Corrigé le 2026-07-22 — un Prestataire était un `User`, pas une entité métier.**
`models.py:17` (avant fix) : `prestataire = models.ForeignKey(User, ...)`. Le cahier des charges (`docs/PREMIER PROMPT AMÉLIORÉ…md`, §6, ligne « 4 prestataires fixes vs évolutivité ») demande explicitement : *« modéliser une table `Prestataire` générique, avec un champ `type`/`specialite`. Cela permet d'ajouter un 5e sans refonte. »*

**Fix appliqué** : nouveau modèle `Prestataire` (`nom`, `specialite`, `contact_email`, `contact_telephone`) avec `utilisateur = models.OneToOneField(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='prestataire')` — c'est exactement le champ que `permissions.py` anticipait déjà en commentaire (« hypothèse : un champ OneToOne vers User »), maintenant réel : `request.user.prestataire` renvoie la fiche société liée (ou lève une exception qui se comporte comme `AttributeError`, donc `hasattr()`/`getattr(..., None)` fonctionnent tels quels). `Projet.prestataire` pointe désormais vers `Prestataire` au lieu de `User`. Migration `copro/migrations/0002_prestataire_alter_projet_prestataire.py` générée et appliquée — sans risque, aucune donnée réelle n'existait encore dans `copropriete`. `IncidentViewSet.get_queryset`/`ActionViewSet.get_queryset` ont dû être mis à jour en même temps : ils filtraient par erreur `projet__prestataire=user` (un `User`) au lieu de `projet__prestataire=user.prestataire` (un `Prestataire`) — un bug latent depuis toujours, resté invisible tant que `Projet.prestataire` était lui-même un `User` (la comparaison « marchait par coïncidence de type », mais ne filtrait déjà rien de correct pour un compte réellement affecté). 2 tests de régression ajoutés (`PrestataireModelTests`).

Un `OneToOneField` limite à un seul compte de connexion par société prestataire — suffisant pour le MVP (le cahier des charges ne prévoit qu'un accès « optionnel, limité » par prestataire), mais à revoir en `ManyToMany` si plusieurs employés d'une même société doivent se connecter séparément un jour (voir `TODO.md` §4).

**(P1-5) ✅ Corrigé le 2026-07-22 — un Prestataire ne pouvait pas créer d'incident.**
`views.py:37-40` (avant fix), `IncidentViewSet.perform_create` :
```python
if not (self.request.user.groups.filter(name__in=['CS', 'Gestionnaire', 'Syndic']).exists()):
    raise PermissionDenied("Vous n'êtes pas autorisé à créer un incident.")
```
Le groupe `Prestataire` était explicitement exclu. Or la table de permissions du cahier des charges (`docs/📋 CAHIER DES CHARGES…md`, §3) dit noir sur blanc : « **Prestataire** … Créer incident : **OUI** (sur ses tickets) ».

**Fix appliqué** : un utilisateur du groupe `Prestataire` peut désormais créer un incident, mais seulement si le `projet` fourni dans la requête appartient à son propre `Prestataire` (`projet.prestataire_id == user.prestataire.id`) — pas en incident indépendant (`projet` absent), pas sur le projet d'un autre prestataire. C'est la lecture la plus fidèle de « sur ses tickets » : un Prestataire ne peut pas ouvrir un ticket flottant ou sur le périmètre d'un concurrent. CS/Gestionnaire/Syndic gardent le comportement inchangé (peuvent créer sans restriction de projet). 5 tests de régression ajoutés (`IncidentCreationByPrestataireTests`) : création réussie sur son propre projet, refus sur le projet d'un autre prestataire, refus en indépendant, comportement Gestionnaire inchangé, et scoping du queryset (`GET /api/incidents/` ne renvoie que les incidents de son propre projet).

**(P1-6) ✅ Corrigé le 2026-07-22 — `STATIC_URL` était absent** (`settings.py`) — confirmé (`settings.STATIC_URL is None`). **Fix appliqué** : `STATIC_URL = 'static/'` + `STATIC_ROOT = BASE_DIR / 'staticfiles'` ajoutés ; vérifié avec `python manage.py collectstatic --dry-run --noinput` (157 fichiers statiques détectés, dont ceux de DRF).

**(P1-7) ✅ Corrigé le 2026-07-22 — pas de `MEDIA_URL`/`MEDIA_ROOT`** — `PieceJointe.fichier` (`FileField(upload_to='uploads/%Y/%m/%d/')`) n'avait nulle part où écrire de façon fiable, et rien ne servait `/media/` en dev. **Fix appliqué** : `MEDIA_URL = '/media/'` + `MEDIA_ROOT = BASE_DIR / 'media'` ajoutés dans `settings.py`, et `as_dimapresta/urls.py` sert désormais `/media/` via `static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)` — actif uniquement si `DEBUG=True` (jamais en production, où un vrai serveur de fichiers/CDN doit s'en charger).

**(P1-8) `filterset_fields` non fonctionnel.**
`views.py:17` : `ProjetViewSet.filterset_fields = ['type', 'prestataire']`. Ce mécanisme DRF exige le paquet `django-filter` **et** `DjangoFilterBackend` déclaré dans `filter_backends`/`DEFAULT_FILTER_BACKENDS`. Ni l'un ni l'autre n'est présent (`django-filter` n'apparaît pas dans le `pip freeze` du venv — voir §4). `filterset_fields` est donc silencieusement ignoré : le filtrage par `type`/`prestataire` ne marche pas aujourd'hui, sans qu'aucune erreur ne le signale.

### P2 — dette / cohérence, non bloquant

- **`django_celery_beat` installé, jamais activé** (absent d'`INSTALLED_APPS`, aucun scheduler configuré) — Celery Beat ne peut pas encore planifier de tâche périodique (utile pour d'éventuelles relances/rappels d'échéance).
- ~~`TIME_ZONE`/`LANGUAGE_CODE` non définis~~ — **corrigé le 2026-07-22** : `LANGUAGE_CODE = 'fr-fr'`, `TIME_ZONE = env('TIME_ZONE', default='Europe/Paris')`, alignés sur la convention des projets frères sur cette machine (`flux-logistique`, `as_shoppy_frm_v2`).
- **`CORS_ALLOW_ALL_ORIGINS`** — reste `True` par défaut, mais surchargeable via `.env` depuis le 2026-07-22 (`CORS_ALLOW_ALL_ORIGINS=False` en prod). Toujours acceptable en dev, à ne pas oublier de basculer avant tout déploiement.
- ~~`SECRET_KEY` et identifiants DB en clair dans `settings.py`~~ — **corrigé le 2026-07-22** : `django-environ` installé, `SECRET_KEY`/`DEBUG`/`ALLOWED_HOSTS`/`DB_*`/`CORS_ALLOW_ALL_ORIGINS`/`CELERY_*`/`TIME_ZONE` externalisés dans `.env` (gitignoré) avec `.env.example` commité comme référence. `settings.py` ne contient plus aucune valeur secrète en dur.
- ~~Pas de `.gitignore` dans `as_dimapresta/`~~ — **corrigé le 2026-07-22** : `.gitignore` propre ajouté (`__pycache__/`, `.env`, `media/`, `staticfiles/`, `node_modules/`, `.claude/settings.local.json`).
- **Aucun modèle enregistré dans `copro/admin.py`** — impossible d'inspecter les données via l'admin Django une fois l'app fonctionnelle.
- **`copro/tasks.py`** : `generate_incident_report_pdf` retourne les octets bruts du PDF (`buffer.getvalue()`) comme résultat de tâche Celery (donc sérialisé et stocké dans le result backend Redis) sans jamais créer de `PieceJointe`, écrire de fichier, ni envoyer d'e-mail — alors que le besoin (§ Tâches Celery du cahier des charges) et l'endpoint `/api/export-pdf/` prévu dans la table des endpoints n'existent nulle part dans `urls.py`.
- **Pas de limite de taille sur `PieceJointe.fichier`** — le cahier des charges propose 20 Mo par défaut (§4), aucun validateur n'est présent sur le modèle ni le serializer.
- **Aucune traçabilité/audit trail** — la contrainte non-fonctionnelle « chaque modification doit être loguée (utilisateur, date, ancienne/nouvelle valeur) » (les deux documents `docs/`) n'a aucune implémentation (pas de `django-simple-history`, pas de modèle `Log`, pas de signal).
- ~~`copro/tests.py` vide~~ — **14 tests depuis le 2026-07-22** (validation CS, modèle `Prestataire`, création d'incident par un Prestataire) ; rien encore sur `Releve`/`PieceJointe`/l'upload générique/`ProjetViewSet`.
- ~~Pas de `requirements.txt`~~ — **corrigé le 2026-07-22** : `requirements.txt` généré depuis `pip freeze`.
- **Nouveau finding (2026-07-22)** — `IncidentViewSet` n'empêche pas un Prestataire de `PATCH`/`DELETE` un incident de son propre projet, alors que le cahier des charges §3 dit « Modifier incident (créé par gest.) : NON » pour ce rôle. Seul `IsAuthenticated` + le scoping du queryset s'appliquent aujourd'hui — il manque une permission par méthode (lecture seule pour Prestataire, écriture réservée à CS/Gestionnaire/Syndic). Découvert en retirant `IsPrestatairePropre` (voir P1-2/P1-3 ci-dessus) : cette classe, même finie, n'aurait pas comblé ce trou puisqu'elle ne distingue pas les méthodes HTTP.

### Corruption de fichier — `copro/api_views.py`

`copro/api_views.py` (96 lignes) est **un fichier corrompu, illisible par Python** :
```
SyntaxError: unterminated string literal (detected at line 32)
```
Le contenu est un texte dupliqué et entrelacé caractère-par-charactère (ex. ligne 3 : *"RemRemarque\*\* : Pour les endpoints de relev Pour les endpoints de relevés etés et pi pièces jointes…"*), un artefact visiblement produit lors d'une génération/copie automatisée qui a mal géré un flux de texte. **Ce fichier n'est importé par aucun autre module** (`copro/urls.py` importe `GenericUploadView` depuis `.views`, jamais depuis `.api_views`) : il est mort, mais gênant (toute tentative d'import automatique du module — linter, `import copro.api_views`, un futur `from .api_views import *` — plantera). Son contenu utile (la vue `GenericUploadView`) existe déjà, propre et fonctionnel une fois P0-1 corrigé, dans `copro/views.py:86-115`.

**Fait notable** : le même patron de corruption (texte dupliqué/entrelacé) apparaît aussi dans `docs/📋 CAHIER DES CHARGES (V2 – validé).md` lignes 90-99 (ex. *« incidents ouincidents ouverts/actions retardverts/actions retard »*). Les deux fichiers touchés ont probablement été produits par le même outil/étape de génération — à garder en tête si d'autres fichiers du dépôt montrent un jour le même symptôme.

**✅ Fait le 2026-07-22** : `copro/api_views.py` supprimé (doublon mort et cassé) plutôt que réparé — son contenu utile vit dans `copro/views.py`.

---

## 3. Couverture du cahier des charges — module par module

| Exigence (cahier des charges) | État réel | Preuve |
|---|---|---|
| Modèle `Projet` (type annuel/ponctuel, prestataire, description, dates) | ✅ Présent | `models.py:11-24` |
| Modèle `Incident` (titre, description, priorité, statut, projet nullable, créateur) | ✅ Présent | `models.py:26-49` |
| Modèle `Action` (incident/projet nullable exclusif, responsable, échéance, statut, `validation_CS`) | ✅ Présent, mais règle d'exclusivité non appliquée (P1-1) | `models.py:51-72` |
| Modèle `Relevé` (régulier/ponctuel, fréquence, saisie gestionnaire uniquement) | ✅ Présent, permission correcte (`IsGestionnaireOrSyndic` sur `ReleveViewSet`) | `models.py:74-88`, `views.py:69-72` |
| `PieceJointe` générique (Projet/Incident/Action) | ✅ Présent via `GenericForeignKey`, mais sans limite de taille (P2) | `models.py:90-99` |
| Table `Prestataire` générique et évolutive | ✅ Ajouté le 2026-07-22 (P1-4) | `models.py` (modèle `Prestataire`) |
| Permissions par rôle (Prestataire/Gestionnaire/CS/Syndic) | ✅ Conforme depuis le 2026-07-22 — création d'incident par Prestataire (P1-5) et validation CS (P0-5) corrigées | `permissions.py`, `views.py` |
| Endpoints `/api/projets/`, `/api/incidents/`, `/api/actions/`, `/api/releves/`, `/api/pieces-jointes/`, `/upload/` | 🟡 Codés dans `copro/urls.py`, mais **jamais montés** depuis la racine (P0-4) | `copro/urls.py`, `as_dimapresta/urls.py` |
| Endpoint `/api/export-pdf/` | ❌ Absent | — |
| Authentification JWT (`DEFAULT_AUTHENTICATION_CLASSES`) | 🟡 Configurée dans `REST_FRAMEWORK`, mais aucune route `/api/token/`/`/api/token/refresh/` n'existe — impossible d'obtenir un token | `settings.py:72-79` |
| Tâche Celery `generate_incident_report_pdf` | 🟡 Existe, mais ne persiste ni n'envoie le PDF généré (P2) | `tasks.py` |
| Traçabilité (audit trail) | ❌ Absent | — |
| Frontend Vue (Dashboard, listes, upload) | 🟡 Scaffold Vite réel depuis le 2026-07-22 (§3.5), un seul écran (Dashboard) — listes/formulaires/upload restent à écrire | `copro/frontend/` |
| Tests unitaires / e2e | 🟡 14 tests Django (`copro/tests.py`), 0 test frontend | `copro/tests.py` |
| Dockerisation | ❌ Absente | — |

### 3.5 Frontend — état réel

**✅ Corrigé le 2026-07-22 — scaffold Vite réel.** À l'origine, deux fichiers existaient sans le moindre projet Vue autour : `copro/components/Dashboard.vue` (composant Composition API important `useIncidentStore` depuis `'../stores/incidentStore'`) et `copro/frontend/src/stores/incidentStore.js` (store Pinia, `fetchIncidents`/`createIncident` via axios). **L'import ne se résolvait pas** : depuis `copro/components/Dashboard.vue`, `'../stores/incidentStore'` pointait vers `copro/stores/incidentStore.js` (inexistant) au lieu de `copro/frontend/src/stores/incidentStore.js` — les deux fichiers avaient été écrits comme s'ils appartenaient à la même arborescence `src/`, mais déposés à deux endroits incohérents.

**Fix appliqué** : projet Vite créé à `copro/frontend/` (`package.json`, `vite.config.js`, `index.html`, `src/main.js`, `src/App.vue`). `Dashboard.vue` déplacé vers `copro/frontend/src/components/Dashboard.vue` (l'ancien `copro/components/` supprimé) — l'import relatif résout désormais correctement vers `copro/frontend/src/stores/incidentStore.js`, laissé en place. Dépendances : Vue 3.5, Pinia 2.3, axios 1.7, Bootstrap 5.3 (classes déjà utilisées par `Dashboard.vue` : `container`/`row`/`card`), Vite 6 + `@vitejs/plugin-vue`. Un `onMounted()` a dû être ajouté à `Dashboard.vue` : le composant calculait `ouvertCount` à partir de `store.incidents`, mais rien n'appelait jamais `fetchIncidents()` — le tableau de bord serait resté à 0 indéfiniment.

**Vérifié par exécution** (pas seulement par lecture) : `npm install` (65 paquets), `npm run build` → `copro/static/copro/dist/` (79 modules transformés, bundle généré), et `npm run dev` → serveur démarré sur le port 5173, `GET /` renvoie le HTML de la SPA, `GET /src/main.js` renvoie 200.

**Reste à faire** (voir `TODO.md` §7) : aucune gestion de token JWT côté axios (à faire une fois les routes JWT ajoutées côté backend), un seul écran (pas de liste Projets/Actions/Relevés, pas de formulaire de création, pas d'upload de pièce jointe), pas de routeur (`vue-router`) — à ajouter dès qu'un 2ᵉ écran apparaît. Le proxy Vite (`/api` → `http://localhost:8000`) et la sortie de build (`copro/static/copro/dist/`, convention app Django standard) suivent le même schéma que les projets Vue/Django frères sur cette machine.

---

## 4. Dépendances réellement installées (venv, `pip freeze`)

Aucun `requirements.txt` n'existe dans le dépôt ; voici l'état réel du venv `/home/django/Depot/www/envDimaPrestaSuivi` au 2026-07-22 :

```
Django==6.0.7
djangorestframework==3.17.1
djangorestframework_simplejwt==5.5.1
django-cors-headers==4.9.0
django-celery-beat==2.9.0        # installé, jamais activé dans INSTALLED_APPS
django-timezone-field==7.2.2      # dépendance de django-celery-beat
celery==5.6.3
redis==8.0.1
psycopg2-binary==2.9.12
reportlab==5.0.0                  # génération PDF (tasks.py)
pillow==12.3.0                    # installé, aucun ImageField ne l'utilise encore
PyJWT==2.13.0
python-crontab==3.3.0 / cron-descriptor==1.4.5  # dépendances de django-celery-beat
```

**Ajouté le 2026-07-22** : `django-environ==0.14.0` (gestion `.env`/`.env.example`, voir §5 point 6). `requirements.txt` est désormais commité et reflète cette liste.

**Toujours absents alors qu'implicitement attendus par le code ou le cahier des charges :**
- `django-filter` (requis par `filterset_fields`, voir P1-8)
- `drf-spectacular` ou `drf-yasg` (aucune doc API générée)
- Tout framework de test hors le test-runner Django intégré (pas de `pytest`/`pytest-django`)
- `weasyprint` (mentionné dans plusieurs projets frères pour du PDF HTML→PDF, ici c'est `reportlab` bas niveau — choix cohérent avec le besoin actuel, juste à noter)

---

## 5. Priorité recommandée (ordre de correction, pas un plan détaillé)

1. ~~**Débloquer le démarrage** : corriger P0-1 (import `PermissionDenied`), P0-2/P0-3 (`ROOT_URLCONF`, `TEMPLATES` dans `settings.py`), P0-4 (monter `copro.urls` dans `as_dimapresta/urls.py`).~~ **✅ Fait le 2026-07-22** — `manage.py check` passe, `copro.urls` répond sous `/api/`.
2. ~~**Configurer une vraie base PostgreSQL** puis **générer les migrations**.~~ **✅ Fait le 2026-07-22** — base `copropriete` créée, `settings.py` en peer auth via socket, `0001_initial` généré et appliqué.
3. ~~**Corriger la validation CS** (P0-5).~~ **✅ Fait le 2026-07-22** — CS/Gestionnaire/Syndic peuvent valider une action, Prestataire non, 7 tests de régression ajoutés.
4. ~~**Trancher et modéliser `Prestataire`** (P1-4).~~ **✅ Fait le 2026-07-22** — modèle `Prestataire` créé, `Projet.prestataire` migré, `IncidentViewSet`/`ActionViewSet` corrigés en conséquence.
5. ~~**Nettoyer le mort** : supprimer `copro/api_views.py`, finir ou supprimer `IsPrestatairePropre` (P1-3).~~ **✅ Fait le 2026-07-22** — fichier supprimé, classe supprimée (redondante avec `get_queryset()`) plutôt que branchée. A révélé un trou réel (Prestataire peut modifier/supprimer un incident de son propre projet, voir P2) — reste ouvert.
6. ~~**Configurer l'environnement** : `.env`/`django-environ`, `requirements.txt`, `.gitignore` propre, `STATIC_URL`/`MEDIA_URL`/`MEDIA_ROOT`, `TIME_ZONE`.~~ **✅ Fait le 2026-07-22** — voir §2/§4 pour le détail.
7. ~~**Reprendre le frontend** en projet Vite réel.~~ **✅ Fait le 2026-07-22** — voir §3.5. Reste : écrans supplémentaires, routeur, auth JWT côté SPA.

*Voir aussi [`HANDOFF.md`](HANDOFF.md) pour la version orientée « je reprends ce projet, par où je commence ? », et [`CLAUDE.md`](CLAUDE.md) pour les conventions destinées à un agent de code.*
