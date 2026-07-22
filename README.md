# as_dimapresta

Application de **gestion de projets et suivi d'incidents** pour une résidence en copropriété : suivi chronologique des incidents, actions correctives et interventions des prestataires (jardinage, sécurité, propreté, piscines), traçabilité des échanges et pièces jointes, supervision par le syndic et le comité de syndic (CS).

> **État actuel du projet (2026-07-22) : le squelette démarre, sa base est migrée, les permissions par rôle sont conformes au cahier des charges et testées, l'environnement est proprement configuré, et un frontend Vite réel existe (un seul écran).**
> `manage.py check`/`migrate` fonctionnent, l'API répond sous `/api/`, `copro/tests.py` a 14 tests verts, `npm run dev`/`build` marchent dans `copro/frontend/`. Reste à faire : routes JWT (absentes des deux côtés), admin vide, et un trou de permission connu (un Prestataire peut modifier/supprimer un incident de son propre projet) — voir **[`TODO.md`](TODO.md)** pour la checklist à jour et **[`HANDOFF.md`](HANDOFF.md)** pour la reprise à froid. Détail vérifié bug par bug : **[`RAPPORT_ETAT_DES_LIEUX.md`](RAPPORT_ETAT_DES_LIEUX.md)**.

## Contexte métier

- **Projet** = contrat annuel (ex. DMR 2026) ou objectif ponctuel (ex. création d'un jardin fruitier).
- **Incident** = ticket, indépendant ou rattaché à un projet.
- **Action** = ligne d'action corrective/préventive, liée à un incident ou un projet.
- **Relevé** = suivi périodique (tâches régulières) ou ponctuel, saisi uniquement par le gestionnaire local.
- **Pièce jointe** = fichier attaché à un projet, un incident ou une action.

**Prestataires suivis** : DMR (jardinage & espaces verts), DAMN (sécurité), MPRO (propreté), MBleu (piscines).

**Rôles** : Prestataire (accès cloisonné à ses propres tickets), Gestionnaire local (CRUD complet, saisie des relevés), Comité de Syndic — CS (lecture transverse, création d'incident, validation d'action), Syndic (CRUD complet).

Le besoin métier complet, la table de permissions et le plan de développement en 5 phases sont détaillés dans `docs/`.

## Stack technique

| Composant | Choix |
|---|---|
| Backend | Django 6.0 + Django REST Framework |
| Authentification | JWT (`djangorestframework-simplejwt`) |
| Tâches asynchrones | Celery + Redis (génération de PDF, notifications) |
| Base de données | PostgreSQL |
| Frontend | Vue 3 (Composition API) + Bootstrap |
| CORS | `django-cors-headers` |

## Structure du dépôt

```
as_dimapresta/
├── manage.py
├── as_dimapresta/        # config projet : settings, urls, wsgi/asgi
└── copro/                # app métier unique : Projet / Incident / Action / Releve / PieceJointe
    ├── models.py
    ├── serializers.py
    ├── views.py           # ViewSets DRF + upload générique de pièces jointes
    ├── permissions.py      # IsGestionnaireOrSyndic / IsCS
    ├── urls.py             # router DRF (monté sous /api/)
    ├── tasks.py            # génération de rapport PDF (Celery)
    └── frontend/            # SPA Vue 3 + Vite (Pinia, axios, Bootstrap 5)
        ├── package.json
        ├── vite.config.js
        └── src/
            ├── App.vue, main.js
            ├── components/  # Dashboard.vue
            └── stores/      # incidentStore.js
docs/                      # cahiers des charges d'origine (besoin métier + plan de dev)
```

## Installation

Un environnement virtuel avec les dépendances existe déjà : `/home/django/Depot/www/envDimaPrestaSuivi`. La base PostgreSQL (`copropriete`) est déjà créée et migrée sur ce poste de dev.

```bash
# 1. Activer l'environnement (ou pip install -r requirements.txt sur un autre poste)
source /home/django/Depot/www/envDimaPrestaSuivi/bin/activate
cd /home/django/Depot/www/envDimaPrestaSuivi/as_dimapresta

# 2. Copier .env.example en .env et adapter les valeurs à l'environnement local
#    (sur ce poste, les valeurs par défaut de .env.example fonctionnent déjà telles quelles :
#    PostgreSQL en peer auth via socket Unix, base `copropriete` créée avec `createdb copropriete`)
cp .env.example .env

# 3. Migrations (déjà appliquées sur ce poste — sans effet si rejoué)
python manage.py makemigrations
python manage.py migrate

# 4. Créer un compte admin
python manage.py createsuperuser

# 5. Lancer le serveur
python manage.py runserver
```

**Dépendances** : voir `requirements.txt` (`Django`, `djangorestframework`, `djangorestframework-simplejwt`, `django-cors-headers`, `django-environ`, `celery`, `redis`, `django-celery-beat`, `psycopg2-binary`, `reportlab`, `pillow`).

### Tâches Celery (une fois le backend fonctionnel)

```bash
# Un serveur Redis doit tourner (broker + result backend)
redis-server

# Worker Celery
celery -A as_dimapresta worker -l info
```

*(Le module `as_dimapresta/celery.py` reste à créer — voir `CLAUDE.md`.)*

### Frontend

```bash
cd copro/frontend
npm install      # déjà fait sur ce poste
npm run dev      # http://localhost:5173 — proxy /api vers http://localhost:8000
npm run build    # → copro/static/copro/dist/ (servi par Django)
```

Un seul écran existe pour l'instant (`Dashboard.vue`). Aucune gestion de token JWT côté SPA — les appels aux endpoints protégés échoueront tant que les routes `/api/token/` ne sont pas ajoutées côté backend (voir `TODO.md`).

## Documentation

- **[`TODO.md`](TODO.md)** — checklist de suivi à jour, cochée au fur et à mesure.
- **[`HANDOFF.md`](HANDOFF.md)** — reprise à froid : c'est quoi ce projet, ce qui est vivant/mort, comment le relancer.
- **[`RAPPORT_ETAT_DES_LIEUX.md`](RAPPORT_ETAT_DES_LIEUX.md)** — audit détaillé du code (bugs vérifiés, écarts avec le cahier des charges).
- **[`CLAUDE.md`](CLAUDE.md)** — conventions de code pour tout agent qui contribue au projet.
- **`docs/`** — cahiers des charges d'origine.
