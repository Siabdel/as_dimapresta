# HANDOFF — `as_dimapresta`

*Document de passation. À lire avant de reprendre ce projet, humain ou agent IA. Dernière mise à jour : 2026-07-22.*

> ⚡ **Mise à jour 2026-07-22 (même jour) — le projet démarre ET la base est migrée.** Les 4 blocages P0 décrits ci-dessous (§4) ont été corrigés : `copro/views.py` importe `PermissionDenied` depuis le bon module, `as_dimapresta/settings.py` a désormais `ROOT_URLCONF`/`TEMPLATES`, `copro.urls` est monté sous `/api/`. Un 5e bug latent (`IncidentViewSet`/`ActionViewSet` sans attribut `queryset`, révélé en montant le router) a été corrigé dans la foulée.
>
> **Suite du même jour** : la base PostgreSQL `copropriete` a été créée et `settings.py` pointe dessus en peer auth via socket Unix (`USER='django'`, `PASSWORD=''`, `HOST='/var/run/postgresql'` — même convention que `flux-logistique`/`dimatlas-logistics` sur cette machine). `makemigrations`/`migrate` ont tourné pour de vrai : `copro/migrations/0001_initial.py` existe et les 5 tables `copro_*` sont en base.
>
> **Suite du même jour (bis)** : P0-5 (validation CS), P1-4 (modèle `Prestataire` dédié — `copro/migrations/0002_...`) et P1-5 (un Prestataire peut créer un incident sur son propre projet) sont également corrigés. `copro/tests.py` compte désormais 14 tests, tous verts.
>
> **Suite du même jour (ter)** : `copro/api_views.py` (mort et corrompu) supprimé ; `IsPrestatairePropre` supprimée plutôt que branchée (redondante avec `get_queryset()` — voir §4). Environnement configuré : `django-environ` + `.env`/`.env.example`, `requirements.txt`, `.gitignore` propre, `STATIC_URL`/`MEDIA_URL`/`MEDIA_ROOT`, `TIME_ZONE`/`LANGUAGE_CODE`. Plus aucun secret en dur dans `settings.py`. **Nouveau finding, non corrigé** : un Prestataire peut aujourd'hui modifier/supprimer un incident de son propre projet, ce que le cahier des charges interdit — découvert en retirant `IsPrestatairePropre` (voir §4).
>
> **Suite du même jour (quater)** : frontend repris en projet Vite réel — `copro/frontend/` (Vue 3 + Pinia + axios + Bootstrap 5). `Dashboard.vue` déplacé vers `src/components/`, chemin d'import vers `incidentStore.js` corrigé, `onMounted()` ajouté pour charger réellement les incidents (jamais fait avant). `npm run dev`/`npm run build` vérifiés par exécution.
>
> **Suite du même jour (quinquies) — analyse critique multi-experts puis Phase 0 de la roadmap V2 attaquée et fermée** : [`RAPPORT_ANALYSE_CRITIQUE_V2.md`](RAPPORT_ANALYSE_CRITIQUE_V2.md) (audit à 7 angles, 2 rounds) et [`ROADMAP_V2.md`](ROADMAP_V2.md) (plan en 6 phases) rédigés, puis la Phase 0 exécutée le jour même : (1) faille d'élévation de privilège CS corrigée (`ActionViewSet` — `validation_CS` n'est plus modifiable que via l'action dédiée `PATCH /api/actions/{id}/valider/`, plus par un `PATCH` générique qui laissait passer d'autres champs) ; (2) `IncidentViewSet` restreint en écriture à `IsGestionnaireOrSyndic` (Prestataire *et* CS ne peuvent plus `PATCH`/`DELETE`) ; (3) question ouverte « multi-résidence ? » tranchée par le commanditaire → nouveau modèle `Residence` (FK requise sur `Projet`/`Incident`, M2M `utilisateurs`), permissions/querysets de `Projet`/`Incident`/`Action`/`Releve` scopés par résidence en plus du rôle ; (4) routes JWT (`/api/token/`, `/api/token/refresh/`) ajoutées et vérifiées en conditions réelles ; (5) superuser créé (`admin`/`admin1234`, dev uniquement) et `copro/admin.py` renseigné (7 modèles) ; (6) commande `manage.py seed_groups` pour les 4 groupes de rôles. `copro/tests.py` : 26/26 verts (12 nouveaux tests de régression). Migration `0003_residence_incident_residence_projet_residence.py` appliquée (base vide au moment du changement).
>
> Le suivi de ce qui reste à faire est maintenant dans **[`TODO.md`](TODO.md)** — c'est la référence à jour, pas les sections qui suivent (qui décrivent l'état *avant* correction, gardées pour comprendre le point de départ).

Ce document répond à une seule question : *« je reprends ce projet, par où je commence ? »*
Pour le détail vérifié bug par bug (fichier:ligne), voir **[`RAPPORT_ETAT_DES_LIEUX.md`](RAPPORT_ETAT_DES_LIEUX.md)**. Pour les conventions de code destinées à un agent, voir **[`CLAUDE.md`](CLAUDE.md)**.

---

## 1. C'est quoi, ce projet ?

Une application de **gestion de projets et suivi d'incidents pour une résidence en copropriété** : suivi chronologique des incidents/actions/interventions des prestataires (jardinage, sécurité, propreté, piscines), traçabilité des échanges et pièces jointes, supervision par un syndic et un comité de syndic (CS).

**Stack visée** (cahier des charges) : Django + DRF + Celery (PDF/emails), PostgreSQL, Vue 3 (Composition API) + Bootstrap, JWT.
**Stack réellement installée** (venv `/home/django/Depot/www/envDimaPrestaSuivi`, listée dans `requirements.txt`) : Django 6.0.7, DRF 3.17, `djangorestframework-simplejwt`, `django-cors-headers`, `django-environ`, Celery 5.6 + Redis, `django-celery-beat` (non activé), `psycopg2-binary`, `reportlab`. Détail complet en §4 du rapport d'état des lieux.

Le cahier des charges complet est dans `docs/` :
- [`docs/📋 CAHIER DES CHARGES (V2 – validé).md`](docs/📋%20CAHIER%20DES%20CHARGES%20(V2%20–%20validé).md) — le besoin métier tranché (rôles, permissions, modèles, endpoints MVP).
- [`docs/PREMIER PROMPT AMÉLIORÉ – Cahier des charges & Plan de développement.md`](docs/PREMIER%20PROMPT%20AMÉLIORÉ%20–%20Cahier%20des%20charges%20&%20Plan%20de%20développement.md) — le contexte complet, les 4 prestataires (DMR/jardinage, DAMN/sécurité, MPRO/propreté, MBleu/piscines), le plan en 5 phases (conception → backend → frontend → tests → déploiement), les questions ouvertes.

## 2. État réel en une phrase

**Le squelette Django existe, une seule app métier (`copro`) porte tous les modèles du cahier des charges (y compris désormais un `Prestataire` dédié), le projet démarre réellement, sa base est migrée, les permissions (validation CS, création d'incident par un Prestataire scopée à son propre projet) sont conformes au cahier des charges et testées (14 tests verts), le code mort a été nettoyé et l'environnement est proprement configuré (`.env`, `requirements.txt`, `.gitignore`, statics/media, fuseau horaire)** — il reste surtout les routes JWT, l'admin, et un trou de permission réel découvert au passage (un Prestataire peut modifier/supprimer un incident de son propre projet). Zéro commit git à ce jour. Suivi détaillé : [`TODO.md`](TODO.md).

## 3. Carte du dépôt — ce qui est vivant, ce qui ne l'est pas

| Dossier/fichier | Statut | Note |
|---|---|---|
| `as_dimapresta/` (settings/urls/wsgi/asgi) | **Fonctionnel et propre** | `ROOT_URLCONF`/`TEMPLATES`/`STATIC_URL`/`MEDIA_URL`/`MEDIA_ROOT` ajoutés, `copro.urls` monté sous `/api/`, secrets externalisés via `django-environ` (`.env`), media servi en dev (corrigé 2026-07-22). |
| `copro/models.py` | **Vivant, fidèle au besoin** | `Prestataire`/`Projet`/`Incident`/`Action`/`Releve`/`PieceJointe` (`Prestataire` ajouté le 2026-07-22) — un bug d'import latent reste (`ValidationError` non importé, P1-1). |
| `copro/views.py` | **S'importe, permissions conformes au cahier des charges** | Import DRF corrigé + `queryset` ajouté ; validation CS et création d'incident par un Prestataire corrigées et testées (2026-07-22). **Trou restant** : rien n'empêche un Prestataire de modifier/supprimer un incident de son propre projet (voir §4). |
| `copro/permissions.py` | **Vivant, allégé** | `IsPrestatairePropre` **supprimée** le 2026-07-22 (redondante avec `get_queryset()` — voir §4) ; ne reste que `IsGestionnaireOrSyndic`/`IsCS`. |
| `copro/urls.py` | **Vivant, monté** | Router DRF inclus sous `/api/` depuis 2026-07-22. |
| `copro/tasks.py` | **Partiel** | Génère un PDF mais ne le persiste/envoie nulle part. |
| `copro/migrations/` | **Vivant** | `0001_initial.py` + `0002_prestataire_alter_projet_prestataire.py` générés et appliqués (2026-07-22) — 6 tables `copro_*` existent dans `copropriete`. |
| `copro/frontend/` | **Vivant — scaffold Vite réel** | Vue 3 + Pinia + axios + Bootstrap 5, `npm run dev`/`build` vérifiés (2026-07-22). Un seul écran (`Dashboard.vue`) ; pas de routeur, pas d'auth JWT côté SPA. |
| `copro/tests.py` | **14 tests, tous verts** | Validation CS, modèle `Prestataire`, création d'incident par un Prestataire. Rien sur `Releve`/`PieceJointe`/l'upload générique. |
| `copro/admin.py` | **Vide** | 0 modèle enregistré — impossible d'inspecter les données via l'admin pour l'instant. |
| Docker / CI | **Absents** | Rien à ce jour. |

## 4. Pièges connus (ne pas re-découvrir à la dure)

- ~~`copro` ne s'importe pas tant que `views.py:5` n'est pas corrigé~~ — **corrigé le 2026-07-22** (`PermissionDenied` importé depuis `rest_framework.exceptions`).
- ~~`manage.py check`/`makemigrations` échouent sur `admin.E403`~~ — **corrigé** (bloc `TEMPLATES` réintroduit dans `settings.py`).
- ~~`runserver` plantera dès la première requête (`ROOT_URLCONF` non défini)~~ — **corrigé** (`ROOT_URLCONF = 'as_dimapresta.urls'` ajouté).
- **Piège révélé en corrigeant ce qui précède** : monter `copro.urls` fait apparaître une `AssertionError` (`basename` non déterminable) si un ViewSet n'a pas d'attribut `queryset` — corrigé pour `IncidentViewSet`/`ActionViewSet` (ajout de `queryset = Model.objects.all()` en plus de `get_queryset()`, qui reste seul responsable du filtrage réel). Si un nouveau ViewSet scope son queryset uniquement via `get_queryset()`, penser à lui donner aussi un attribut `queryset` ou un `basename` explicite dans `router.register()`.
- ~~La validation d'action par le CS était un `elif` mort~~ — **corrigé le 2026-07-22** (`views.py`) : condition spécifique testée en premier, `(IsCS | IsGestionnaireOrSyndic)()` pour couvrir les trois rôles autorisés à valider (cahier des charges §3). 7 tests de régression dans `copro/tests.py`.
- ~~Un « Prestataire » était un simple `User`~~ — **corrigé le 2026-07-22** : modèle `Prestataire` dédié (`nom`, `specialite`, contact), lié à un compte via `OneToOneField(User, related_name='prestataire')`. `Projet.prestataire` pointe maintenant vers `Prestataire`. Un compte = une seule société liée pour l'instant (suffisant pour le MVP, voir `TODO.md` §4 si plusieurs comptes par société sont nécessaires un jour).
- ~~Le code contredisait le cahier des charges sur la création d'incident par un Prestataire~~ — **corrigé le 2026-07-22** : un Prestataire peut créer un incident, mais seulement sur l'un de ses propres projets (pas en indépendant, pas sur le projet d'un autre prestataire).
- ~~`copro/api_views.py` mort et corrompu~~ — **supprimé le 2026-07-22**.
- ~~`IsPrestatairePropre` déclarée mais jamais branchée~~ — **supprimée le 2026-07-22**, pas finie. Elle dupliquait exactement ce que `get_queryset()` fait déjà (le queryset scopé s'applique *avant* `check_object_permissions`, donc l'objet est déjà garanti appartenir au bon prestataire) et, même finie, elle n'aurait rien changé au trou ci-dessous (elle ne distingue pas les méthodes HTTP).
- **Nouveau finding, non corrigé (découvert le 2026-07-22 en retirant `IsPrestatairePropre`)** : `IncidentViewSet` n'empêche pas un Prestataire de `PATCH`/`DELETE` un incident de son propre projet, alors que le cahier des charges §3 dit « Modifier incident (créé par gest.) : NON » pour ce rôle. Il manque une permission par méthode (lecture seule pour Prestataire, écriture réservée à CS/Gestionnaire/Syndic).
- **`django-filter` n'est pas installé** mais `ProjetViewSet.filterset_fields` en dépend — le filtre par `type`/`prestataire` est silencieusement inactif.
- **Aucune route JWT n'existe** (`/api/token/`) alors que `REST_FRAMEWORK` exige une authentification JWT par défaut — personne ne peut s'authentifier tant que ces vues ne sont pas ajoutées à `urls.py`.

Détail complet, avec citations `fichier:ligne` et sévérité (P0/P1/P2), dans [`RAPPORT_ETAT_DES_LIEUX.md`](RAPPORT_ETAT_DES_LIEUX.md).

## 5. Comment lancer le projet aujourd'hui

```bash
# Activer le venv (déjà créé, dépendances déjà installées — pip install -r requirements.txt sur un autre poste)
source /home/django/Depot/www/envDimaPrestaSuivi/bin/activate
cd /home/django/Depot/www/envDimaPrestaSuivi/as_dimapresta

python manage.py check           # ✅ 0 erreur
python manage.py migrate         # ✅ déjà appliqué (base copropriete, peer auth via socket) — sans effet si rejoué
python manage.py runserver
```

La configuration (secrets, DB, Celery, fuseau horaire) vit dans `.env` (non commité — voir `.env.example` pour la liste des clés et leur valeur par défaut) et est lue via `django-environ`. La base `copropriete` (PostgreSQL local, `HOST='/var/run/postgresql'`, `USER='django'`, pas de mot de passe — peer auth, même convention que les projets frères sur cette machine) est créée et migrée. L'API (`/api/projets/`, `/api/incidents/`, `/api/actions/`, `/api/releves/`, `/api/pieces-jointes/`, `/api/upload/`) est déjà joignable en HTTP.

```bash
# Frontend (dans un autre terminal)
cd copro/frontend
npm install    # déjà fait, seulement si node_modules a été nettoyé
npm run dev    # http://localhost:5173, proxy /api → http://localhost:8000
```

**Reste à faire** (suivi détaillé et coché au fur et à mesure dans [`TODO.md`](TODO.md)) :
1. Créer un superuser (`python manage.py createsuperuser`) et enregistrer les modèles dans `copro/admin.py` pour pouvoir inspecter les données (dont créer les 4 fiches `Prestataire` réelles).
2. Ajouter les routes JWT (`/api/token/`, `/api/token/refresh/` via `rest_framework_simplejwt`) — aucune route d'authentification n'existe encore, donc personne ne peut obtenir de token en HTTP.
3. Combler le trou de permission décrit en §4 (un Prestataire peut modifier/supprimer un incident de son propre projet).

Sans authentification opérationnelle (point 2), tous les endpoints protégés par `IsAuthenticated` renverront 401/403 tant qu'aucun token ne peut être obtenu.

## 6. Documents de référence

- **[`TODO.md`](TODO.md)** — checklist de suivi, à jour, cochée au fur et à mesure — la référence pour « qu'est-ce qui reste à faire ».
- **[`RAPPORT_ETAT_DES_LIEUX.md`](RAPPORT_ETAT_DES_LIEUX.md)** — audit complet, bug par bug, avec sévérité et citations de code.
- **[`CLAUDE.md`](CLAUDE.md)** — conventions de code pour tout agent (Claude Code ou autre) qui reprend ce dépôt.
- **[`README.md`](README.md)** — présentation du projet et procédure d'installation cible.
- **`docs/`** — les deux cahiers des charges d'origine (besoin métier, permissions, plan de développement en 5 phases).
