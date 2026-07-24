# CLAUDE.md — `as_dimapresta`

Guide pour tout agent (Claude Code ou autre) travaillant sur ce dépôt. **Mis à jour le 2026-07-22** : squelette Django + une app métier (`copro`), aucun commit. Après la vague de correctifs de démarrage (P0-1 à P0-5, P1-4/P1-5, nettoyage du mort, environnement propre), une analyse critique multi-experts a été menée le même jour ([`RAPPORT_ANALYSE_CRITIQUE_V2.md`](RAPPORT_ANALYSE_CRITIQUE_V2.md)) et sa Phase 0 ([`ROADMAP_V2.md`](ROADMAP_V2.md)) exécutée : la faille d'élévation de privilège CS sur `Action` est corrigée (validation désormais via l'action dédiée `PATCH /api/actions/{id}/valider/`, plus par PATCH générique), `IncidentViewSet` restreint en écriture à `IsGestionnaireOrSyndic` (Prestataire et CS ne peuvent plus PATCH/DELETE), les routes JWT (`/api/token/`, `/api/token/refresh/`) existent et sont vérifiées, un superuser et `copro/admin.py` (7 modèles) existent, et **le projet est passé en multi-résidence** : nouveau modèle `Residence` (FK requise sur `Projet`/`Incident`, M2M `utilisateurs`), tous les querysets scopés en plus par résidence. `copro/tests.py` : 26 tests de régression, tous verts. Il reste : peupler les résidences/prestataires réels, le frontend (JWT côté SPA, écrans au-delà du dashboard), l'audit trail, et le reste de la feuille de route V2 — voir `TODO.md`/`ROADMAP_V2.md`.

Reprise à froid : **[`HANDOFF.md`](HANDOFF.md)**. Checklist de suivi à jour : **[`TODO.md`](TODO.md)**. Audit complet bug par bug (état avant Phase 0) : **[`RAPPORT_ETAT_DES_LIEUX.md`](RAPPORT_ETAT_DES_LIEUX.md)**. Analyse critique multi-experts + verdict : **[`RAPPORT_ANALYSE_CRITIQUE_V2.md`](RAPPORT_ANALYSE_CRITIQUE_V2.md)**. Feuille de route en 6 phases : **[`ROADMAP_V2.md`](ROADMAP_V2.md)**. Besoin métier validé : `docs/`.

---

## Le projet en une phrase

Gestion de projets et suivi d'incidents pour une ou plusieurs résidences en copropriété (4 prestataires : DMR/jardinage, DAMN/sécurité, MPRO/propreté, MBleu/piscines), avec permissions cloisonnées par rôle (Prestataire/Gestionnaire local/CS/Syndic) **et par résidence** (modèle `Residence`, ajouté le 2026-07-22), traçabilité chronologique et pièces jointes.

**Stack** : Django 6.0.7 · DRF 3.17 (JWT via `simplejwt`) · Celery 5.6 + Redis · PostgreSQL · `django-environ` · Vue 3 (Composition API) + Bootstrap. Venv : `/home/django/Depot/www/envDimaPrestaSuivi` — dépendances listées dans `requirements.txt` (`pip install -r requirements.txt` pour reproduire l'environnement).

---

## État réel — à lire avant de coder quoi que ce soit

**Démarrage débloqué le 2026-07-22** — `python manage.py check` renvoie 0 erreur, `copro.urls` répond sous `/api/`. Ce qui a été corrigé :
1. `copro/views.py:5` importait `PermissionDenied` depuis `rest_framework.permissions` (n'existe pas là) → corrigé (`rest_framework.exceptions`).
2. `as_dimapresta/settings.py` n'avait ni `ROOT_URLCONF` ni `TEMPLATES` → les deux ajoutés.
3. `as_dimapresta/urls.py` ne montait pas `copro.urls` → `path('api/', include('copro.urls'))` ajouté.
4. Conséquence directe de 3. : `IncidentViewSet`/`ActionViewSet` n'avaient pas d'attribut `queryset` (seulement `get_queryset()`), ce que le router DRF exige pour déduire un `basename` — jamais visible tant que `copro.urls` n'était pas importé. Corrigé (`queryset = Model.objects.all()` ajouté ; `get_queryset()` reste seul responsable du filtrage réel par rôle).

**Base de données — configurée et migrée le 2026-07-22** : `copropriete` (PostgreSQL local), connexion en peer auth via socket Unix (`USER='django'`, `PASSWORD=''`, `HOST='/var/run/postgresql'` dans `settings.py` — même convention que les projets frères sur cette machine, ex. `flux-logistique/config/.env`). `copro/migrations/0001_initial.py` puis `0002_prestataire_alter_projet_prestataire.py` générées et appliquées ; les 6 tables `copro_*` existent en base.

**Validation CS — corrigée et testée le 2026-07-22** : `ActionViewSet.get_permissions()` teste désormais la condition spécifique (`partial_update` + `validation_CS` dans le body) en premier, avec `(IsCS | IsGestionnaireOrSyndic)()` — CS, Gestionnaire et Syndic peuvent tous valider une action (cahier des charges §3), Prestataire et un utilisateur sans rôle non.

**Modèle `Prestataire` + permissions Prestataire — corrigés et testés le 2026-07-22** (P1-4/P1-5) : nouveau modèle `Prestataire` (`nom`, `specialite`, `contact_email`, `contact_telephone`, `utilisateur` en `OneToOneField(User, related_name='prestataire')`) ; `Projet.prestataire` pointe désormais vers `Prestataire` au lieu de `User`. `IncidentViewSet.perform_create` autorise maintenant un Prestataire à créer un incident, mais seulement sur l'un de ses propres projets (`projet.prestataire_id == user.prestataire.id`) — pas en indépendant, pas sur le projet d'un autre prestataire. `IncidentViewSet.get_queryset`/`ActionViewSet.get_queryset` corrigés au passage (filtraient par erreur sur `user` au lieu de `user.prestataire`). `copro/tests.py` : 14 tests au total, tous verts.

**Nettoyage du mort + environnement — fait le 2026-07-22** : `copro/api_views.py` (corrompu, jamais importé) supprimé. `IsPrestatairePropre` (`permissions.py`) **supprimée** plutôt que branchée — voir « Fichier/classe supprimés » ci-dessous pour le raisonnement, qui a fait remonter un vrai trou de permission encore ouvert. Environnement : `django-environ` installé, tous les secrets/paramètres (`SECRET_KEY`, `DEBUG`, `DB_*`, `CORS_*`, `CELERY_*`, `TIME_ZONE`) déplacés dans `.env` (gitignoré) avec `.env.example` comme référence ; `requirements.txt` généré ; `.gitignore` propre ; `STATIC_URL`/`STATIC_ROOT`/`MEDIA_URL`/`MEDIA_ROOT` ajoutés (media servi en dev via `static()` dans `urls.py`) ; `LANGUAGE_CODE = 'fr-fr'`, `TIME_ZONE = 'Europe/Paris'` (surchargeable via `.env`).

**P1-1/P1-8 corrigés + 4 fiches `Prestataire` réelles créées le 2026-07-23** : `ValidationError` importé dans `models.py` (`django.core.exceptions`), `ActionSerializer.validate()` appelle désormais explicitement `Action(incident=..., projet=...).clean()` (règle XOR incident/projet réellement appliquée via l'API, y compris en PATCH partiel) — DRF n'appelant jamais `Model.clean()` de lui-même. `django-filter` installé + `django_filters` dans `INSTALLED_APPS` + `DEFAULT_FILTER_BACKENDS` (`DjangoFilterBackend` + `SearchFilter`) dans `REST_FRAMEWORK` : `filterset_fields`/`search_fields`, déclarés sur `ProjetViewSet` mais silencieusement ignorés jusque-là, fonctionnent enfin. Fixture `copro/fixtures/prestataires.json` (`pk` fixes 1-4, `loaddata` donc idempotent) : DMR/jardinage, DAMN/sécurité, MPRO/propreté, MBleu/piscines — `contact_email`/`contact_telephone` laissés vides (pas de vraies coordonnées connues), aucun compte `utilisateur` lié pour l'instant. Chargée avec `python manage.py loaddata prestataires`. `copro/tests.py` : 35 tests, tous verts.

**Ce qui reste à faire, dans l'ordre (voir [`TODO.md`](TODO.md) et [`ROADMAP_V2.md`](ROADMAP_V2.md) pour la checklist complète) :**
1. Créer la/les résidence(s) **réelle(s)** (nom/adresse effectifs) — seule la résidence pilote (`seed_pilot`) existe à ce jour.
2. Lier des comptes de connexion aux 4 fiches `Prestataire` (`Prestataire.utilisateur`) une fois ces comptes décidés.
3. Frontend : JWT, navbar, `vue-router` et listes Incidents/Projets/Actions faits (2026-07-23, voir plus bas) — restent Relevés/Pièces jointes, un vrai formulaire de sélection de prestataire (pas d'endpoint `/api/prestataires/`), et une suite de tests JS (aucune à ce jour).

*(Tranché le 2026-07-22 : le Syndic garde le droit de saisir des relevés au même titre que le Gestionnaire local — `ReleveViewSet` inchangé.)*

Détail complet + bugs P1/P2 restants dans `RAPPORT_ETAT_DES_LIEUX.md` (état avant Phase 0) et `RAPPORT_ANALYSE_CRITIQUE_V2.md` (analyse du 2026-07-22, avec statut de correction à jour).

## Fichier/classe supprimés — ne pas les recréer sans relire pourquoi

- **`copro/api_views.py`** (supprimé) était **corrompu** (texte dupliqué/entrelacé, `SyntaxError` à l'import) et n'était référencé nulle part (`copro/urls.py` importe `.views`, pas `.api_views`). Son contenu utile (`GenericUploadView`) existe déjà, propre, dans `copro/views.py:86-115` — ne jamais le recopier comme référence si on le retrouve dans un vieux commit/backup.
- **`IsPrestatairePropre`** (`copro/permissions.py`, supprimée) faisait doublon avec `get_queryset()` : le routeur DRF applique le queryset scopé *avant* `check_object_permissions`, donc un objet atteint via `get_object()` appartient déjà forcément au bon prestataire — brancher cette classe n'aurait rien ajouté. Elle ne distinguait pas non plus les méthodes HTTP, donc même branchée elle n'aurait pas comblé le trou qu'elle a fait remonter (`IncidentViewSet` n'empêchait ni Prestataire ni CS de `PATCH`/`DELETE` un incident — **corrigé le 2026-07-22** via `IncidentViewSet.get_permissions()`, voir `RAPPORT_ANALYSE_CRITIQUE_V2.md` #2). Si un besoin de permission par objet réapparaît (ex. un ViewSet dont `get_queryset()` ne suffit pas à scoper), écrire une nouvelle classe consciente de `request.method`, pas ressusciter celle-ci telle quelle.

---

## Structure de l'app `copro`

```
copro/
  models.py        ← Residence, Prestataire, Projet, Incident, Action, Releve, PieceJointe (GenericForeignKey)
  serializers.py   ← un ModelSerializer par modèle + ActionValidationSerializer (validation CS seule)
  views.py         ← ViewSets DRF + GenericUploadView (upload générique par content_type/object_id)
  permissions.py   ← IsGestionnaireOrSyndic, IsCS (IsPrestatairePropre supprimée, voir rapport P1-2/P1-3)
  urls.py          ← DefaultRouter (projets/incidents/actions/releves/pieces-jointes) + upload/
  tasks.py         ← generate_incident_report_pdf (Celery, reportlab) — ne persiste pas encore le PDF
  admin.py         ← 7 modèles enregistrés (list_display/list_filter/search_fields de base)
  management/commands/seed_groups.py ← crée les 4 groupes de rôles
  management/commands/seed_pilot.py ← résidence pilote + comptes Gestionnaire/Syndic/CS
  management/commands/seed_demo_data.py ← données de démo (voir SCENARIO_DEMO.md), jamais pour la prod
  fixtures/prestataires.json ← les 4 fiches Prestataire réelles (pk fixes 1-4), `loaddata prestataires`
  tests.py         ← 32 tests (validation CS + faille corrigée, modèle Prestataire, création
                       d'incident par un Prestataire, permissions Incident, scoping Residence,
                       validation Action.clean() via l'API, filterset_fields, fixture Prestataire)
  frontend/        ← projet Vite réel (Vue 3 + Pinia + axios + Bootstrap 5), scaffoldé
                       le 2026-07-22 — voir rapport §3.5 et section Frontend ci-dessous
```

Une seule app métier existe (`copro`) — pas d'architecture multi-vertical à ce stade. Si le projet grossit vers plusieurs domaines (ex. facturation syndic séparée de la gestion d'incidents), évaluer un découpage en apps à ce moment-là, pas avant.

## Conventions à respecter

### Modèles

- **Statuts** : `CharField(choices=...)` avec des tuples `(valeur, label)` en français — le pattern déjà utilisé dans `models.py` (`Incident.STATUT_CHOICES`, `Action.STATUT_CHOICES`, etc.). Pas de `TextChoices`/enum externe introduit pour l'instant — rester cohérent avec l'existant tant qu'aucun besoin de state machine n'apparaît.
- **Règle d'exclusivité `Action.incident` XOR `Action.projet`** : la validation vit dans `Action.clean()` (`ValidationError` importé depuis `django.core.exceptions`). **`ActionSerializer.validate()` appelle `Action(incident=..., projet=...).clean()` explicitement** (corrigé le 2026-07-23, P1-1) — DRF n'appelle jamais `Model.clean()` automatiquement, donc tout nouveau `clean()` ajouté sur un modèle doit suivre le même pattern (instancier, appeler `.clean()`, reconvertir `django.core.exceptions.ValidationError` en `rest_framework.serializers.ValidationError`) plutôt que de compter sur DRF pour le faire.
- **Pièces jointes** : toujours via le pattern `GenericForeignKey` déjà en place (`PieceJointe.content_type`/`object_id`), jamais une FK dédiée par modèle — c'est le mécanisme qui permet d'attacher un fichier à un Projet, un Incident ou une Action sans dupliquer le champ.
- **`Prestataire`** : modèle dédié depuis le 2026-07-22 (`nom`, `specialite`, `contact_email`, `contact_telephone`, `utilisateur` en `OneToOneField(User, related_name='prestataire')`). `Projet.prestataire` pointe vers `Prestataire`, pas vers `User`. Pour retrouver la fiche société d'un utilisateur connecté : `request.user.prestataire` (ou `getattr(request.user, 'prestataire', None)` pour éviter l'exception si le compte n'est lié à aucune fiche). Un compte = une seule fiche prestataire pour l'instant (`OneToOneField`) — passer en `ManyToMany` seulement si plusieurs employés d'une même société doivent se connecter séparément (voir `TODO.md` §4).
- **`Residence`** : modèle ajouté le 2026-07-22 (question ouverte « multi-résidence ? » du cahier des charges, tranchée par le commanditaire ce jour-là : oui, dès maintenant). `Projet.residence` et `Incident.residence` sont des FK **requises** (`on_delete=PROTECT`) — y compris `Incident.residence` pour un incident indépendant (sans projet). `Residence.utilisateurs` (`ManyToManyField(User, related_name='residences')`) rattache les rôles internes (Gestionnaire/Syndic/CS) aux résidences qu'ils gèrent ; un Prestataire n'a pas besoin de ce rattachement, il est déjà scopé via la propriété de ses `Projet`. Quand un `Incident` a un `projet`, `IncidentSerializer.validate()` **force** `residence = projet.residence` (ignore toute valeur envoyée par le client) — ne jamais faire confiance à une `residence` fournie par le client si un `projet` est présent.

### Permissions

Le rôle d'un utilisateur passe par les **groupes Django** (`user.groups.filter(name=...)`), pas par un champ dédié : `'Prestataire'`, `'Gestionnaire'`, `'Syndic'`, `'CS'`. Trois classes de permission DRF existent dans `permissions.py` :
- `IsGestionnaireOrSyndic` — CRUD complet (Projets, Relevés).
- `IsCS` — création d'incident, validation d'action.
- Le filtrage réel des prestataires se fait dans `get_queryset()` de chaque ViewSet (`qs.filter(projet__prestataire=prestataire)`, où `prestataire = getattr(user, 'prestataire', None)`) — `IsPrestatairePropre` a été **supprimée** le 2026-07-22 (elle dupliquait ce filtrage sans y ajouter de valeur, voir « Fichier/classe supprimés » plus haut). Ne pas la recréer pour un besoin similaire ; écrire plutôt une permission consciente de `request.method` si un scoping objet-par-objet devient nécessaire.
- **Scoping par résidence (ajouté le 2026-07-22)** : pour les rôles internes (CS/Gestionnaire/Syndic), `get_queryset()` de `ProjetViewSet`/`IncidentViewSet`/`ActionViewSet`/`ReleveViewSet` filtre en plus par `residence__in=user.residences.all()` — un Gestionnaire non rattaché à une résidence voit un queryset vide sur elle, quel que soit son rôle. Un Prestataire n'a pas besoin de ce filtre (déjà scopé par la propriété de ses `Projet`).
- **Création d'incident par un Prestataire** (`IncidentViewSet.perform_create`) : autorisée depuis le 2026-07-22, mais seulement si `serializer.validated_data['projet'].prestataire_id == user.prestataire.id` — pas en incident indépendant (`projet` absent), pas sur le projet d'un autre prestataire. C'est la lecture retenue de « OUI (sur ses tickets) » (cahier des charges §3). Pour un rôle interne créant un incident, la même méthode vérifie que la `residence` ciblée (directe ou dérivée du `projet`) fait partie de `user.residences.all()`.
- **Validation CS sur `Action`** : ne passe plus que par l'action dédiée `PATCH /api/actions/{id}/valider/` (`ActionValidationSerializer`, seul `validation_CS` en écriture), permission `[IsCS | IsGestionnaireOrSyndic]`. Le `PATCH`/`PUT` générique sur `Action` est réservé à `IsGestionnaireOrSyndic` sans exception (`validation_CS`/`date_validation` sont en lecture seule dans `ActionSerializer`) — **corrigé le 2026-07-22** après qu'un `PATCH` générique conditionné par la présence de `validation_CS` dans le body permettait à un CS de modifier d'autres champs en même temps (voir `RAPPORT_ANALYSE_CRITIQUE_V2.md` #1). Ne pas revenir à un `get_permissions()` qui décide en inspectant le contenu du payload — utiliser une action DRF dédiée pour tout comportement qui doit changer selon des champs spécifiques, pas selon l'action générique.
- **`IncidentViewSet` écriture restreinte (corrigé le 2026-07-22)** : `update`/`partial_update`/`destroy` nécessitent `IsGestionnaireOrSyndic` — ni Prestataire ni CS ne peuvent modifier/supprimer un incident, conformément au cahier des charges §3 (« Modifier incident : NON » pour ces deux rôles). Avant ce fix, seul `IsAuthenticated` + le scoping du queryset s'appliquaient.

Avant d'ajouter une règle de permission, vérifier la table de rôles dans `docs/📋 CAHIER DES CHARGES (V2 – validé).md` §3 — et si le code s'en écarte, le signaler plutôt que de trancher silencieusement (c'est exactement ce qui s'est passé pour P1-5, maintenant corrigé).

### DRF

- Un `ModelViewSet` par modèle, `get_queryset()` scope toujours par rôle/utilisateur (jamais `queryset = Model.objects.all()` nu dès qu'un rôle est cloisonné — voir `IncidentViewSet`/`ActionViewSet` pour le pattern).
- `get_permissions()` peut varier par action (voir `ActionViewSet`) — **attention à l'ordre des conditions** : un `elif` qui teste un `self.action` déjà couvert par la branche `if` précédente ne se déclenchera jamais. C'était un bug réel (P0-5, corrigé le 2026-07-22) : la condition la plus spécifique doit être testée en premier. Pour combiner plusieurs rôles autorisés sur une même action, composer les permissions DRF avec `|`/`&` (`(IsCS | IsGestionnaireOrSyndic)()`) plutôt que les empiler dans la liste retournée (qui fait un ET, pas un OU).
- Router central : `copro/urls.py` (`DefaultRouter`), à inclure depuis `as_dimapresta/urls.py` sous un préfixe `api/`.

### Celery

- **`as_dimapresta/celery.py` créé le 2026-07-23** — n'existait pas avant (`__init__.py` était vide), donc `celery -A as_dimapresta worker` plantait à la résolution de l'app : bug latent depuis l'origine, seulement noté « reste à créer » dans le vieux `README.md`, jamais corrigé jusqu'à la mise en place du déploiement Docker (voir plus bas). Pattern standard : `Celery('as_dimapresta')` + `app.config_from_object('django.conf:settings', namespace='CELERY')` + `app.autodiscover_tasks()`, importé depuis `as_dimapresta/__init__.py` (`celery_app = ...`). Les settings `CELERY_BROKER_URL`/`CELERY_RESULT_BACKEND`/etc. existaient déjà dans `settings.py` et n'ont pas changé.
- Une seule tâche à ce jour : `generate_incident_report_pdf` (`copro/tasks.py`) — génère un PDF avec `reportlab`, ne le persiste pas. Avant d'en ajouter d'autres, décider où le résultat doit vivre (nouveau `PieceJointe` ? e-mail direct ?) plutôt que de renvoyer des octets bruts comme résultat de tâche.
- `django-celery-beat` est installé mais absent d'`INSTALLED_APPS` — l'activer avant d'écrire une tâche planifiée (relances, rappels d'échéance). Pas de service `beat` dans `docker-compose.yml` pour la même raison (rien à planifier pour l'instant).

### Déploiement Docker — `Dockerfile`, `docker/`, `docker-compose.yml` (2026-07-23)

Stack complète, vérifiée en conditions réelles (`docker compose --env-file .env.docker up --build` → 5 services `healthy`, migrations appliquées, login JWT à travers nginx, dashboard SPA fonctionnel) :
- **`Dockerfile`** (racine) — image backend (Django/Gunicorn *et* Celery, même image, seule la commande change). `psycopg2-binary` est un wheel autonome, pas besoin de `libpq-dev`/`gcc` ; `postgresql-client` est installé pour `pg_isready` (attente de la base dans l'entrypoint). Utilisateur non-root (`appuser`, **avec** home dir — `--no-create-home` fait planter le control-socket de gunicorn qui écrit dans `$HOME/.gunicorn/`, ne pas le réintroduire).
- **`docker/django/entrypoint.sh`** — attend Postgres, puis migrate/collectstatic/`seed_groups` **seulement si `RUN_MIGRATIONS=1`** (posé uniquement sur le service `web` dans `docker-compose.yml`) : `web` et `celery` démarrent en parallèle au premier `up`, donc laisser les deux migrer la même base vierge en même temps serait une course.
- **`docker/nginx/Dockerfile`** — build multi-étage : étage 1 (`node:20-alpine`) construit la SPA avec `WORKDIR /build/copro/frontend`, ce qui fait résolver `vite.config.js`'s `outDir: '../static/copro/dist'` (convention existante, non modifiée) vers `/build/copro/static/copro/dist` — c'est ce chemin qu'il faut copier dans l'étage 2, pas `/build/copro/frontend/dist`. Étage 2 (`nginx:alpine`) sert ce build directement en statique à `/` (avec fallback SPA `try_files ... /index.html`, prépare `vue-router`) — **la SPA n'est jamais servie via `collectstatic`/`STATIC_ROOT`** : les assets Vite référencent des chemins racine (`/assets/...`), pas `/static/copro/dist/assets/...`, donc namespacer par `collectstatic` casserait les références. `/static/` (admin, DRF) et `/media/` sont servis par nginx depuis des volumes docker nommés partagés avec le conteneur `web`.
- **`.env.docker.example`** (→ copier en `.env.docker`, gitignoré) — config docker-compose, **distincte de `.env.example`** (dev local, peer auth via socket Unix) : ici `DB_PASSWORD` est obligatoire (auth TCP), `DEBUG=False` par défaut. Contient aussi `POSTGRES_DB`/`POSTGRES_USER`/`POSTGRES_PASSWORD` (dupliqués de `DB_NAME`/`DB_USER`/`DB_PASSWORD` — voir point suivant), à garder synchronisés. `DB_HOST`/`CELERY_BROKER_URL`/`CELERY_RESULT_BACKEND` ne sont volontairement **pas** dans ce fichier : ils sont fixés en dur dans `docker-compose.yml` (topologie du réseau docker, jamais un secret) pour ne jamais pouvoir être écrasés par une valeur locale erronée.
- **Piège corrigé le 2026-07-23** : le service `db` lisait à l'origine ses identifiants via une substitution `${DB_NAME}`/`${DB_USER}`/`${DB_PASSWORD}` de premier niveau dans `docker-compose.yml` — ça ne fonctionne QUE si `--env-file .env.docker` est passé sur la ligne de commande. Oublié (`docker compose up --build -d` tout court, ce qui arrive), Compose retombe silencieusement sur le `.env` du dev local (peer auth, mot de passe vide) pour **ce service précis**, alors que `web`/`celery` (déjà en `env_file: .env.docker`) continuaient de lire les bonnes valeurs — un mésappariement d'identifiants entre `db` et `web`, silencieux. Corrigé : `db` utilise désormais `env_file: .env.docker` comme les deux autres (d'où les clés `POSTGRES_*` dupliquées dans `.env.docker`, puisque l'image postgres officielle attend ce nommage-là, pas `DB_*`) ; le healthcheck (`pg_isready -U "$$POSTGRES_USER" ...`) utilise `$$` (pas `$`) pour être résolu par le shell **dans le conteneur**, pas par Compose au parsing. Conséquence : `--env-file .env.docker` reste recommandé (voir plus bas) mais n'est plus indispensable à la correction — l'oublier ne peut plus produire une config incohérente entre services, seulement au pire un service qui manque de valeurs. `docker compose ... config` permet de vérifier les valeurs résolues avant `up` en cas de doute.
- Lancer avec `docker compose --env-file .env.docker up --build` (le flag `--env-file` est recommandé : sinon Compose charge quand même `.env`, le fichier du dev local, ce qui produit des warnings `The "q"/"u" variable is not set` bénins — `.env` contient un `SECRET_KEY` avec des `$` non échappés que le parseur de Compose interprète à tort comme des références de variable — mais n'affecte plus la configuration réelle des conteneurs depuis le point précédent).
- Port hôte nginx configurable (`NGINX_PORT`, défaut `8090` — `8080` collisionne souvent sur une machine partagée).
- Pas de TLS/HTTPS dans cette stack — reverse proxy/certbot à ajouter avant tout déploiement exposé publiquement.

### Frontend Vue — `copro/frontend/`

Projet Vite réel depuis le 2026-07-22 (Vue 3 Composition API, Pinia, axios, Bootstrap 5) :
```bash
cd copro/frontend
npm run dev     # http://localhost:5173, proxy /api → http://localhost:8000
npm run build   # → copro/static/copro/dist/ (convention app Django standard)
```
- **`vue-router` ajouté le 2026-07-23** (`src/router/index.js`) : routes `/` (`Dashboard.vue`), `/incidents`, `/projets`, `/actions`. Pas de garde d'authentification dans le routeur lui-même — `App.vue` gate déjà tout (affiche `Login.vue` tant que `authStore.isAuthenticated` est faux, sinon `Navbar.vue` + `<router-view>`), doublonner cette logique dans un `beforeEach` n'apporterait rien.
- **`Navbar.vue`** — liens conditionnels par rôle via un nouveau store `meStore.js` (`GET /api/me/`, voir plus bas) : `canSeeProjets` masque le lien Projets pour CS/Prestataire (`ProjetViewSet` est `IsGestionnaireOrSyndic` exclusif, y compris en lecture).
- **`IncidentsList.vue`/`ProjetsList.vue`/`ActionsList.vue`** — chacun : table + formulaire de création basique. Pattern à suivre pour tout nouvel écran de liste : `onMounted()` appelle `store.fetchX().catch(() => {})` (l'erreur est déjà dans `store.error`, le `.catch` évite juste une unhandled rejection dans la console — voir `Dashboard.vue`). `ActionsList.vue` a en plus le bouton « Valider » (visible seulement si `meStore.canValiderAction`), qui appelle `actionStore.validerAction()` → `PATCH /api/actions/{id}/valider/`, jamais le endpoint générique. **Simplifications assumées** (documentées dans `TODO.md`, pas des bugs) : pas de sélecteur de prestataire sur le formulaire Projet (pas d'endpoint `/api/prestataires/`), une Action se crée toujours assignée à soi-même (pas de sélecteur de responsable, pas d'endpoint de liste d'utilisateurs), le formulaire d'incident pour un rôle interne ne crée que des incidents indépendants (pas de sélection de projet depuis cet écran).
- **`GET /api/me/` (`MeView`, `copro/views.py`, ajouté le 2026-07-23)** — seul moyen pour un Prestataire de découvrir l'id de son propre projet côté frontend : il ne peut pas lister `/api/projets/` (`IsGestionnaireOrSyndic` exclusif), donc sans cet endpoint, `IncidentsList.vue` n'aurait aucun moyen de peupler un sélecteur de projet pour lui. `MeView` n'expose que les projets du **prestataire du compte connecté lui-même** (`request.user.prestataire.projets`) — ça ne contourne aucune permission existante sur `ProjetViewSet`, ne pas confondre les deux si un besoin de liste générale de projets apparaît un jour pour Prestataire/CS (ce serait un changement de permission à part entière, à trancher explicitement).
- Store Pinia par domaine métier (`src/stores/incidentStore.js`, `src/stores/authStore.js`, `src/stores/meStore.js`, `src/stores/projetStore.js`, `src/stores/actionStore.js`) — un store par ressource/domaine, pas un store fourre-tout.
- Appels API en chemin relatif (`http.get('/api/incidents/')`) : ça marche en dev via le proxy Vite et en prod parce que la SPA est servie par Django sur le même host — ne jamais coder une URL absolue (`http://localhost:8000/...`) en dur.
- **Gestion de token JWT côté axios — ajoutée le 2026-07-23** (`src/api/http.js` + `src/stores/authStore.js`) : `http.js` exporte une instance axios dédiée (pas l'import global `axios`) avec un intercepteur de requête qui pose `Authorization: Bearer <access>`, et un intercepteur de réponse qui, sur 401, tente un refresh (`POST /api/token/refresh/`) puis rejoue la requête une seule fois (`config._retry`) — si le refresh échoue aussi, `authStore.logout()` vide les tokens et l'UI retombe sur `Login.vue`. `authStore.login()`/`refreshAccessToken()` utilisent `axios` **brut** (pas `http.js`) : faire autrement boucle l'intercepteur sur lui-même dès que le refresh échoue. Tokens persistés en `localStorage` (`access_token`/`refresh_token`). **Tout nouveau store qui appelle l'API doit importer `http` depuis `src/api/http.js`, jamais `axios` directement** — sinon la requête part sans JWT et échoue en 401 (c'était le bug avant ce correctif, voir `incidentStore.js` pour le pattern à suivre).
- Classes Bootstrap (`container`, `row`, `card`…) directement dans les templates, CSS importé une fois dans `main.js` (`bootstrap/dist/css/bootstrap.min.css`) — pas de framework CSS supplémentaire.

## Skill routing

⚠️ Ce venv/dépôt partage sa stack (Django + DRF + Celery + Vue + Bootstrap) avec des projets frères (`as_shoppy_frm_v2`, `as_cmdb_inventory`…), et certains skills globaux installés (`django-pro`, `drf-api`, `celery-tasks`, `bootstrap-ui`, `vue-frontend`, `docker`, `deploiement`, `export-compta`, `realtime-sse`, `run-as-shoppy-frm`) décrivent explicitement les conventions d'**AS-Shopy FRM v2** (`core/enums.py`, `WorkflowMixin`, `ChoiceEnum`, verticaux multiples…). **Rien de tout ça n'existe dans `as_dimapresta`** — ne pas appliquer ces patterns ici (pas de `ChoiceEnum`, pas de `WorkflowMixin`, une seule app `copro`). Utiliser plutôt le skill local **`dimapresta`** (`.claude/skills/dimapresta/SKILL.md`) pour les conventions spécifiques à ce dépôt.

Skills transverses (génériques, utilisables tels quels ici) :
- Bug/erreur/comportement inattendu → `/debug-investigate` ou `/investigate`
- Revue de code avant merge → `/review`
- Spec/backlog → `/spec`
- Sauvegarder/reprendre le contexte de travail → `/context-save` / `/context-restore`
- Ship/déploiement → `/ship` ou `/land-and-deploy` (Docker existe depuis le 2026-07-23, voir `docker-compose.yml` — aucune CI n'existe encore ici, à mettre en place avant d'utiliser ce skill pour de vrai)

## Commandes courantes

```bash
source /home/django/Depot/www/envDimaPrestaSuivi/bin/activate
cd /home/django/Depot/www/envDimaPrestaSuivi/as_dimapresta

python manage.py check               # ✅ 0 erreur depuis le 2026-07-22
python manage.py makemigrations copro
python manage.py migrate             # ✅ déjà appliqué (base copropriete) — sans effet si rejoué
python manage.py runserver
python manage.py test copro           # ✅ 35/35
python manage.py loaddata prestataires # charge les 4 fiches Prestataire réelles (idempotent, pk fixes)
python manage.py seed_groups          # crée les 4 groupes de rôles (idempotent)
python manage.py seed_pilot           # résidence pilote + comptes Gestionnaire/Syndic/CS (idempotent)
python manage.py seed_demo_data       # données + mots de passe de démo (idempotent, jamais en prod) — voir SCENARIO_DEMO.md

# Docker (voir CLAUDE.md §Déploiement Docker et MANUEL_UTILISATION.md pour le détail)
cp .env.docker.example .env.docker && "adapter SECRET_KEY/DB_PASSWORD"
docker compose --env-file .env.docker up --build

./smoke.sh                            # smoke test HTTP de bout en bout (dev) — nécessite les 3 commandes seed ci-dessus
BASE=http://localhost:8090 ./smoke.sh # même chose, contre la stack Docker
```

## Ce qui ne fonctionne pas / dette connue

Voir `RAPPORT_ETAT_DES_LIEUX.md` (état avant Phase 0), `RAPPORT_ANALYSE_CRITIQUE_V2.md` (analyse à jour avec statut de correction) et `TODO.md`/`ROADMAP_V2.md` pour la liste complète et sévérité. En résumé (après le chantier frontend du 2026-07-23) : résidence(s) réelle(s) et rattachement des comptes prestataires (`Prestataire.utilisateur`) encore à faire, le Syndic peut saisir des relevés sans que ce soit tranché avec le commanditaire, pas d'écran Relevés/Pièces jointes ni `/api/prestataires/`, couverture de test backend toujours incomplète (rien sur `Releve`/`PieceJointe`/l'upload générique), aucune suite de tests JS, aucune traçabilité/audit trail malgré l'exigence explicite du cahier des charges.

## Tests — état actuel

```
copro : 35/35 ✅
  ActionValidationCSPermissionTests        — validation d'une Action (CS/Gestionnaire/Syndic) + faille CS corrigée
  PrestataireModelTests                    — modèle Prestataire distinct du compte User
  IncidentCreationByPrestataireTests       — création d'incident scopée au propre projet/résidence
  IncidentWritePermissionTests             — PATCH/DELETE incident réservé à Gestionnaire/Syndic
  ResidenceScopingTests                    — Projet/Incident scopés par résidence, pas seulement par rôle
  ActionCleanValidationTests               — règle XOR incident/projet (Action.clean()) réellement appliquée (P1-1)
  ProjetFilterTests                        — filterset_fields fonctionne enfin (P1-8, django-filter)
  PrestataireFixtureTests                  — les 4 fiches Prestataire réelles chargées par la fixture
  MeEndpointTests                          — /api/me/ : rôles/résidences, et projets du prestataire connecté seulement
```

Rien sur `Releve`/`PieceJointe`/l'upload générique, ni sur `ProjetViewSet` au-delà du scoping résidence. Tout nouveau code métier doit arriver avec ses tests dans `copro/tests.py` (ou un package `copro/tests/` si le volume le justifie) — au minimum : statut HTTP par rôle, scoping du queryset (rôle + résidence), transitions/validations invalides rejetées.
