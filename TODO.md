# TODO — `as_dimapresta`

*Checklist de suivi, dérivée de la priorité recommandée dans [`RAPPORT_ETAT_DES_LIEUX.md`](RAPPORT_ETAT_DES_LIEUX.md) §5. Mise à jour à chaque point traité — ne pas laisser diverger de l'état réel du code. Dernière mise à jour : 2026-07-23.*

## 1. Débloquer le démarrage
- [x] **P0-1** — corriger l'import `PermissionDenied` dans `copro/views.py` (`rest_framework.exceptions`, pas `rest_framework.permissions`). *(2026-07-22)*
- [x] **P0-2** — ajouter `ROOT_URLCONF` dans `as_dimapresta/settings.py`. *(2026-07-22)*
- [x] **P0-3** — ajouter un bloc `TEMPLATES` dans `as_dimapresta/settings.py`. *(2026-07-22)*
- [x] **P0-4** — monter `copro.urls` sous `/api/` dans `as_dimapresta/urls.py`. *(2026-07-22)*
- [x] **P0-4bis** (révélé par P0-4) — ajouter `queryset` sur `IncidentViewSet`/`ActionViewSet` pour que le router DRF déduise un `basename`. *(2026-07-22)*

## 2. Configurer une vraie base PostgreSQL + migrations
- [x] Créer la base `copropriete` (`createdb copropriete`, propriétaire `django`). *(2026-07-22)*
- [x] Remplacer les identifiants placeholders (`votre_user`/`votre_mdp`) dans `settings.py` → peer auth via socket Unix (`USER='django'`, `PASSWORD=''`, `HOST='/var/run/postgresql'`), même convention que les projets frères sur cette machine (`flux-logistique/config/.env`). *(2026-07-22)*
- [x] `python manage.py makemigrations copro` → `copro/migrations/0001_initial.py` généré. *(2026-07-22)*
- [x] `python manage.py migrate` → toutes les migrations appliquées (`admin`, `auth`, `contenttypes`, `copro`, `sessions`). *(2026-07-22)*
- [x] Vérifié : 8 tables `copro_*` existent bien dans `copropriete` (`\dt copro_*` — 5 à l'origine, +1 avec `Prestataire`, +2 avec `Residence` dont la table intermédiaire implicite `copro_residence_utilisateurs` du M2M), `manage.py check` toujours à 0 erreur.
- [x] Créer un superuser (`python manage.py createsuperuser --noinput`, dev local) pour pouvoir se connecter à `/admin/` et tester l'API à la main. *(2026-07-22 — identifiants dev : `admin`/`admin1234`, à changer avant tout partage de l'environnement.)*
- [x] Enregistrer les modèles dans `copro/admin.py` (6 modèles + `Residence`, `list_display`/`list_filter`/`search_fields` de base). *(2026-07-22)*
- [x] Tranché : connexion DB (et tous les autres secrets/paramètres d'environnement) déplacés vers `django-environ`/`.env` — voir §6. *(2026-07-22)*

## 3. Bugs métier restants (P0/P1 du rapport)
- [x] **P0-5** — la validation CS était un `elif` mort dans `ActionViewSet.get_permissions` (`copro/views.py`). Corrigé : la condition spécifique (`partial_update` + `validation_CS` dans le body) est testée en premier, avec `(IsCS | IsGestionnaireOrSyndic)()` (composition de permissions DRF) pour que CS, Gestionnaire *et* Syndic puissent tous valider, conformément au cahier des charges §3. 7 tests de régression ajoutés dans `copro/tests.py` (`ActionValidationCSPermissionTests`), tous verts. *(2026-07-22)*
- [x] **P1-5** — tranché : un Prestataire **peut** créer un incident, mais seulement sur l'un de ses propres projets (`IncidentViewSet.perform_create`), pas en incident indépendant ni sur le projet d'un autre prestataire — conforme au cahier des charges §3 (« OUI sur ses tickets »). `IncidentViewSet.get_queryset`/`ActionViewSet.get_queryset` corrigés au passage (filtraient par erreur sur `user` au lieu de `user.prestataire`, latent depuis toujours mais masqué par l'absence du modèle `Prestataire`). 5 tests de régression ajoutés (`IncidentCreationByPrestataireTests`). *(2026-07-22)*
- [x] **P1-2/P1-3** — `IsPrestatairePropre` **supprimée** (`copro/permissions.py`), pas finie/branchée. Analyse : son `has_object_permission` duplique exactement ce que `get_queryset()` fait déjà (le routeur DRF applique le queryset scopé *avant* `check_object_permissions`, donc l'objet est déjà garanti appartenir au bon prestataire une fois qu'on l'atteint) — et elle ne fait pas de distinction lecture/écriture (`request.method`), donc même « finie » elle n'aurait pas comblé le vrai trou (un Prestataire peut aujourd'hui PATCH/DELETE un incident de son propre projet, alors que le cahier des charges dit « Modifier incident : NON » pour ce rôle — **nouveau finding, non corrigé, ajouté ci-dessous**). Import `IsPrestatairePropre` retiré de `copro/views.py`. *(2026-07-22)*
- [x] **Trou de permission `IncidentViewSet`** — corrigé le 2026-07-22 (`copro/views.py::IncidentViewSet.get_permissions`) : `update`/`partial_update`/`destroy` sont désormais réservés à `IsGestionnaireOrSyndic`, quel que soit ce que `get_queryset()` rend visible. L'analyse multi-experts du même jour ([`RAPPORT_ANALYSE_CRITIQUE_V2.md`](RAPPORT_ANALYSE_CRITIQUE_V2.md) #2) a montré que le trou touchait aussi **CS** (pas seulement Prestataire, comme documenté ici initialement) — le fix couvre les deux. 6 tests de régression (`IncidentWritePermissionTests`).
- [x] **Élévation de privilège CS sur `Action`, nouveau finding du 2026-07-22** — `ActionViewSet.get_permissions()` accordait un accès en écriture complet dès que `validation_CS` apparaissait dans le body d'un `PATCH`, sans vérifier que c'était le seul champ modifié (un CS pouvait donc faire passer `description`/`responsable`/`echeance` en même temps). Corrigé : `validation_CS`/`date_validation` sont désormais en lecture seule dans `ActionSerializer` ; seule l'action dédiée `PATCH /api/actions/{id}/valider/` (nouveau `ActionValidationSerializer`, champs limités à `validation_CS`/`date_validation`) permet à CS/Gestionnaire/Syndic de valider. Détail : [`RAPPORT_ANALYSE_CRITIQUE_V2.md`](RAPPORT_ANALYSE_CRITIQUE_V2.md) #1. 2 tests de régression ajoutés.
- [ ] **P1-1** — importer `ValidationError` dans `copro/models.py` et faire appeler `Action.clean()`/`full_clean()` réellement depuis `ActionSerializer.validate()` (DRF ne l'appelle pas tout seul).
- [ ] **P1-8** — installer `django-filter` et déclarer `DjangoFilterBackend` si le filtrage par `type`/`prestataire` sur `ProjetViewSet` doit vraiment fonctionner (aujourd'hui `filterset_fields` est silencieusement ignoré).

## 4. Modèle `Prestataire` (P1-4)
- [x] Créer un modèle `Prestataire` dédié (`nom`, `specialite`, `contact_email`, `contact_telephone`) + `utilisateur` (`OneToOneField(User, related_name='prestataire')`) pour lier un compte de connexion à sa fiche société. `Projet.prestataire` pointe désormais vers `Prestataire`, plus vers `User`. Migration `copro/migrations/0002_prestataire_alter_projet_prestataire.py` générée et appliquée (aucune donnée réelle à migrer — base encore vide). 2 tests de régression ajoutés (`PrestataireModelTests`). *(2026-07-22)*
- [ ] Créer les 4 fiches `Prestataire` réelles (DMR/jardinage, DAMN/sécurité, MPRO/propreté, MBleu/piscines) — via l'admin une fois `copro/admin.py` renseigné (§2), ou une commande `manage.py`/fixture.
- [ ] Pas d'endpoint API dédié (`/api/prestataires/`) — absent du MVP du cahier des charges, à ajouter si un jour un CRUD Prestataire est nécessaire côté frontend.
- [ ] `OneToOneField` limite à un seul compte de connexion par prestataire — si plusieurs employés d'une même société doivent se connecter séparément, passer à une relation `ManyToMany` (migration non triviale si des comptes existent déjà, donc à trancher tôt si le besoin est confirmé).

## 4bis. Modèle `Residence` (multi-site) — décidé et implémenté le 2026-07-22
- [x] Question ouverte n°4 du cahier des charges (« multi-résidence ? ») tranchée par le commanditaire : **oui, dès maintenant**. Modèle `Residence` créé (`nom`, `adresse`, `code_postal`, `ville`, `utilisateurs` en `ManyToManyField(User, related_name='residences')` — un compte Syndic peut couvrir plusieurs résidences, un Gestionnaire local en général une seule).
- [x] `Projet.residence` (FK requise, `on_delete=PROTECT`) et `Incident.residence` (FK requise, `on_delete=PROTECT` — toujours renseignée, y compris pour un incident indépendant sans projet ; `IncidentSerializer.validate()` la dérive automatiquement de `projet.residence` quand un projet est fourni, ignore toute valeur envoyée par le client dans ce cas). Migration `copro/migrations/0003_residence_incident_residence_projet_residence.py` générée et appliquée (base vide au moment du changement, aucune donnée à migrer).
- [x] `get_queryset()` de `ProjetViewSet`/`IncidentViewSet`/`ActionViewSet`/`ReleveViewSet` scope désormais aussi par `residence__in=user.residences.all()` pour les rôles internes (CS/Gestionnaire/Syndic) — avant ce changement, ces rôles voyaient (et pouvaient modifier) toutes les résidences sans distinction, ce qui n'était pas un problème tant qu'une seule résidence existait. `IncidentViewSet.perform_create` vérifie en plus qu'un rôle interne ne crée un incident que sur une résidence à laquelle il est rattaché. 4 tests de régression (`ResidenceScopingTests` + 1 dans `IncidentCreationByPrestataireTests`).
- [ ] Pas d'endpoint API dédié (`/api/residences/`) ni d'écran frontend pour gérer `Residence.utilisateurs` — pour l'instant, uniquement gérable via l'admin (`copro/admin.py::ResidenceAdmin`, `filter_horizontal`).
- [x] Résidence pilote créée + un compte par rôle interne rattaché, via `python manage.py seed_pilot` (`copro/management/commands/seed_pilot.py`, idempotent) : `Residence.objects.get_or_create(nom='Résidence Pilote')` + `gestionnaire_pilote`/`syndic_pilote`/`cs_pilote` (mots de passe générés aléatoirement à la création, affichés une seule fois en sortie de commande — à récupérer sur l'exécution initiale, pas stockés en clair). Vérifié en conditions réelles (`runserver` + JWT + `GET` sur les 4 endpoints scopés, tous 200). *(2026-07-23)* Reste à créer la/les résidence(s) **réelle(s)** (nom/adresse effectifs) quand ils seront connus.
- [ ] Décider si `Prestataire` doit aussi porter une notion de résidence par défaut/principale, ou rester purement scoped via `Projet.residence` (le choix actuel) — à réévaluer si un Prestataire a des besoins d'accès résidence-par-résidence plus fins que "voit tout ce qui appartient à ses propres projets".

## 5. Authentification / sécurité
- [x] Ajouter les routes JWT (`TokenObtainPairView`/`TokenRefreshView` de `rest_framework_simplejwt`) dans `as_dimapresta/urls.py` (`/api/token/`, `/api/token/refresh/`) — vérifié en conditions réelles (`runserver` + `curl`, 200 sur les deux). *(2026-07-22)*
- [x] Créer les groupes Django (`Prestataire`, `Gestionnaire`, `Syndic`, `CS`) via une commande dédiée : `python manage.py seed_groups` (`copro/management/commands/seed_groups.py`). *(2026-07-22)*
- [ ] Le frontend n'a toujours aucune gestion de token JWT côté axios (voir §7) — les routes existent côté backend mais rien ne les consomme encore côté SPA.

## 6. Hygiène projet
- [x] `requirements.txt` — généré depuis `pip freeze` (venv `envDimaPrestaSuivi`), inclut désormais `django-environ`. *(2026-07-22)*
- [x] `django-environ` + `.env`/`.env.example` — `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `DB_*`, `CORS_ALLOW_ALL_ORIGINS`, `CELERY_*`, `TIME_ZONE` externalisés. `.env` (valeurs réelles de dev) gitignoré, `.env.example` (placeholders + instructions) commité. `settings.py` lit via `environ.Env.read_env(BASE_DIR / '.env')`. *(2026-07-22)*
- [x] `.gitignore` propre dans `as_dimapresta/` — `__pycache__/`, `.env`, `media/`, `staticfiles/`, `node_modules/`, `.claude/settings.local.json` (mais pas `.claude/skills/`, qui reste commité). *(2026-07-22)*
- [x] `STATIC_URL`/`STATIC_ROOT`, `MEDIA_URL`/`MEDIA_ROOT` dans `settings.py` — vérifié avec `collectstatic --dry-run` (157 fichiers statiques détectés). Servi en dev via `static()` dans `as_dimapresta/urls.py` (actif seulement si `DEBUG=True`). *(2026-07-22)*
- [x] `TIME_ZONE`/`LANGUAGE_CODE` explicites — `fr-fr` + `Europe/Paris` (`TIME_ZONE` surchargeable via `.env`), aligné sur la convention des projets frères sur cette machine (`flux-logistique`, `as_shoppy_frm_v2`). *(2026-07-22)*
- [ ] Limite de taille sur `PieceJointe.fichier` (20 Mo proposés dans le cahier des charges).
- [x] Premier commit git — `e5ea3ef` (squelette + Phase 0) puis `4790e8f` (résidence pilote + comptes). *(2026-07-22/23)*

## 7. Dette plus lointaine (non urgente)
- [x] Supprimer `copro/api_views.py` (fichier mort et corrompu, voir rapport). *(2026-07-22)*
- [ ] Persister/envoyer le PDF généré par `copro/tasks.py::generate_incident_report_pdf` au lieu de renvoyer des octets bruts.
- [ ] Traçabilité/audit trail (exigence explicite du cahier des charges, aucune implémentation à ce jour).
- [ ] Tests — `copro/tests.py` a désormais 26 tests (validation CS §3 + faille d'élévation de privilège corrigée, modèle `Prestataire`, création d'incident par un Prestataire, permissions d'écriture `IncidentViewSet`, scoping par `Residence`), mais rien sur `Releve`/`PieceJointe`/l'upload générique, ni sur `ProjetViewSet` au-delà du scoping résidence.
- [x] **Frontend Vue réel** — projet Vite scaffoldé à `copro/frontend/` (Vue 3 + Pinia + axios + Bootstrap 5). `Dashboard.vue` déplacé de `copro/components/` (supprimé) vers `copro/frontend/src/components/`, chemin d'import vers `incidentStore.js` désormais correct. `onMounted()` ajouté au composant pour déclencher `fetchIncidents()` (jamais appelé auparavant — le tableau de bord restait toujours à 0). `npm run dev` (proxy `/api` → `:8000`, port 5173) et `npm run build` (→ `copro/static/copro/dist/`) vérifiés tous les deux. `node_modules/`/`dist/` gitignorés, `package.json`/`package-lock.json` commités. *(2026-07-22)*
- [ ] **Suite frontend** : pas d'authentification côté SPA (aucun token JWT géré par axios) — à faire une fois les routes JWT ajoutées (§5). Un seul composant (`Dashboard.vue`) — listes Projets/Incidents/Actions, formulaires de création, upload de pièces jointes restent à écrire. Pas de routeur (`vue-router`) — à ajouter dès qu'une 2e vue apparaît.
- [ ] Dockerisation.

---

Détail vérifié (fichier:ligne, sévérité) pour chaque point : [`RAPPORT_ETAT_DES_LIEUX.md`](RAPPORT_ETAT_DES_LIEUX.md). Vue d'ensemble reprise à froid : [`HANDOFF.md`](HANDOFF.md).
