# Manuel d'utilisation — `as_dimapresta`

*Rédigé le 2026-07-23, mis à jour le même jour (navbar + listes Incidents/Projets/Actions). Décrit l'état réel de l'application à cette date — pas une cible. Pour la feuille de route, voir [`TODO.md`](TODO.md)/[`ROADMAP_V2.md`](ROADMAP_V2.md).*

Ce manuel s'adresse à toute personne qui doit **utiliser** l'application (gestionnaire, syndic, membre du CS, prestataire) ou la **faire tourner** (démo, dev, déploiement). Pour contribuer au code, voir [`CLAUDE.md`](CLAUDE.md).

---

## 1. Ce que l'application fait aujourd'hui

`as_dimapresta` centralise le suivi d'une ou plusieurs résidences en copropriété : contrats avec les prestataires (jardinage, sécurité, propreté, piscines), incidents signalés, actions correctives, relevés périodiques, pièces jointes.

**Important — soyez honnête sur le périmètre actuel :** l'écran web (la SPA Vue) propose un tableau de bord, et des listes + formulaires de création basique pour Incidents/Projets/Actions (navigation via la barre en haut, adaptée au rôle connecté). **Les Relevés et les Pièces jointes n'ont toujours aucun écran — ni le rattachement d'un Projet à un Prestataire (pas d'endpoint `/api/prestataires/`) — et se gèrent via l'interface d'administration Django (`/admin/`) ou directement via l'API.** Ce n'est pas un défaut caché : c'est l'état du développement, documenté dans `TODO.md` §7 (« Suite frontend »).

## 2. Les rôles

| Rôle | Groupe Django | Peut faire |
|---|---|---|
| **Prestataire** | `Prestataire` | Voir/créer un incident, mais uniquement sur ses propres projets. Ne peut pas modifier/supprimer un incident, ni en créer un indépendant. |
| **Gestionnaire local** | `Gestionnaire` | CRUD complet sur Projets/Incidents/Actions, saisie des Relevés — sur les résidences auxquelles il est rattaché. |
| **Comité de Syndic (CS)** | `CS` | Lecture transverse, création d'incident, validation d'une Action (`validation_CS`) — pas de modification d'incident. |
| **Syndic** | `Syndic` | Même périmètre que Gestionnaire (CRUD complet + saisie de relevés), sur ses résidences. |

Un utilisateur voit uniquement les données des **résidences** auxquelles il est rattaché (`Residence.utilisateurs`) — sauf un Prestataire, qui est scopé par la propriété de ses propres Projets, indépendamment de tout rattachement à une résidence.

## 3. Se connecter

L'application utilise des tokens JWT. Depuis la SPA (`http://localhost:5173` en dev, ou l'URL de votre déploiement Docker), l'écran de connexion demande identifiant + mot de passe. Une fois connecté, un bouton **Déconnexion** apparaît en haut à droite.

Depuis l'API directement :

```bash
curl -X POST http://localhost:8000/api/token/ \
  -H "Content-Type: application/json" \
  -d '{"username": "votre_identifiant", "password": "votre_mot_de_passe"}'
# → {"access": "...", "refresh": "..."}
```

Utiliser le token `access` dans l'en-tête `Authorization: Bearer <access>` de chaque appel suivant. Un token access expire après un court délai ; utiliser `/api/token/refresh/` avec le `refresh` pour en obtenir un nouveau (la SPA le fait automatiquement).

## 4. Le tableau de bord (SPA)

Après connexion, une barre de navigation en haut donne accès à 4 écrans (les liens affichés dépendent du rôle — voir §2) :

- **Tableau de bord** — une carte « Incidents ouverts », qui compte les incidents au statut `ouvert` visibles par l'utilisateur connecté (donc déjà filtrés par rôle et par résidence — deux personnes connectées en même temps peuvent voir un chiffre différent, c'est normal).
- **Incidents** — liste + formulaire de création. Un Prestataire choisit un projet (parmi les siens uniquement) ; un rôle interne (CS/Gestionnaire/Syndic) choisit une résidence et crée un incident indépendant (pas de sélection de projet depuis cet écran, pour rester simple — voir l'admin pour le reste).
- **Projets** — liste + formulaire de création (résidence, type, date de début). Masqué pour CS et Prestataire (`ProjetViewSet` ne leur est pas accessible, même en lecture — voir §2). Le rattachement à un prestataire se fait depuis l'admin (pas de sélecteur ici, faute d'endpoint `/api/prestataires/`).
- **Actions** — liste + formulaire de création (toujours assignée à vous-même), et un bouton **Valider** pour CS/Gestionnaire/Syndic (jamais pour Prestataire) sur les actions pas encore validées.

## 5. Gérer les données via l'admin Django

Ce que la SPA ne couvre pas encore (Relevés, Pièces jointes, rattachement Projet↔Prestataire) passe par **l'admin Django**, qui reste aussi l'outil le plus complet pour tout le reste.

Accès : `http://localhost:8000/admin/` (dev) ou `http://<votre-domaine>/admin/` (Docker), avec un compte superuser (`python manage.py createsuperuser`) — l'admin n'applique **pas** les mêmes restrictions de rôle que l'API : un superuser y voit et modifie tout, tous rôles et résidences confondus. Ce n'est pas un outil à donner à un Gestionnaire ou un CS en usage courant, seulement à un administrateur technique.

Modèles enregistrés : `Residence`, `Prestataire`, `Projet`, `Incident`, `Action`, `Releve`, `PieceJointe` — listes filtrables/recherchables de base (`list_filter`, `search_fields`), rien de plus élaboré pour l'instant.

## 6. Utiliser l'API directement

Tous les endpoints sont sous `/api/`, protégés par JWT (sauf `/api/token/` et `/api/token/refresh/`), et respectent les mêmes règles de rôle/résidence que la SPA (contrairement à l'admin).

| Endpoint | Méthodes | Notes |
|---|---|---|
| `/api/projets/` | GET/POST/PATCH/DELETE | Réservé à Gestionnaire/Syndic. Filtrable par `?type=`, `?prestataire=`, `?residence=`. |
| `/api/incidents/` | GET/POST/PATCH/DELETE | POST ouvert à tous les rôles internes + Prestataire (sur son propre projet uniquement). PATCH/DELETE réservés à Gestionnaire/Syndic. |
| `/api/actions/` | GET/POST/PATCH/DELETE | PATCH/DELETE génériques réservés à Gestionnaire/Syndic. |
| `/api/actions/{id}/valider/` | PATCH | Validation CS d'une action (`{"validation_CS": true}`) — CS, Gestionnaire ou Syndic. C'est le **seul** moyen de modifier `validation_CS`, le PATCH générique sur `/api/actions/{id}/` ne le permet plus. |
| `/api/releves/` | GET/POST/PATCH/DELETE | Réservé à Gestionnaire/Syndic. |
| `/api/pieces-jointes/` | GET/POST/PATCH/DELETE | Ou `POST /api/upload/` (upload générique par `content_type`/`object_id`, voir `copro/views.py::GenericUploadView`). |

Exemple, créer un incident indépendant en tant que Gestionnaire :

```bash
curl -X POST http://localhost:8000/api/incidents/ \
  -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d '{"titre": "Fuite hall A", "description": "...", "priorite": "haute", "residence": 1}'
```

## 7. Déploiement

### 7.1 Développement local (sans Docker)

```bash
source /home/django/Depot/www/envDimaPrestaSuivi/bin/activate
cd /home/django/Depot/www/envDimaPrestaSuivi/as_dimapresta
cp .env.example .env   # adapter si besoin
python manage.py migrate
python manage.py runserver          # backend : http://localhost:8000

cd copro/frontend
npm install
npm run dev                          # frontend : http://localhost:5173 (proxy /api → :8000)
```

Une base PostgreSQL locale (peer auth via socket Unix par défaut) et Redis (pour Celery) doivent tourner. Voir `README.md`/`CLAUDE.md` pour le détail.

### 7.2 Docker (stack complète)

Cinq services orchestrés par `docker-compose.yml` : `db` (PostgreSQL), `redis`, `web` (Django/Gunicorn), `celery` (worker), `nginx` (reverse proxy + sert la SPA buildée).

```bash
cp .env.docker.example .env.docker
# éditer .env.docker : SECRET_KEY (générer une vraie clé), DB_PASSWORD au minimum

docker compose --env-file .env.docker up --build
```

L'application est alors disponible sur `http://localhost:8090` (port configurable via `NGINX_PORT` dans `.env.docker`). Premier démarrage : le service `web` applique les migrations et `collectstatic` automatiquement (voir `docker/django/entrypoint.sh`) ; il faut ensuite créer un compte :

```bash
docker compose --env-file .env.docker exec web python manage.py createsuperuser
```

**Ne jamais confondre `.env` (dev local, peer auth) et `.env.docker` (conteneurs, auth PostgreSQL par mot de passe)** — ce sont deux fichiers distincts, tous les deux gitignorés, chacun avec son `.example` commité comme référence.

Si vous lancez `docker compose` sans `--env-file .env.docker`, vous verrez des lignes `WARN ... The "q"/"u" variable is not set` — sans gravité (Compose charge quand même `.env`, le fichier du dev local, dont le `SECRET_KEY` contient des `$` que son parseur interprète à tort comme des références de variable), mais gardez `--env-file .env.docker` par habitude : c'est ce qui est vérifié et documenté partout ailleurs dans ce dépôt.

**Limitations connues de cette stack** : pas de TLS/HTTPS (à ajouter avant toute exposition publique — reverse proxy externe ou certbot) ; pas de service `beat` (aucune tâche périodique n'existe encore côté Celery) ; le validateur de taille sur les pièces jointes (20 Mo visés au cahier des charges) n'existe que côté nginx (`client_max_body_size`), pas encore côté Django.

### 7.3 Vérifier que tout fonctionne : `smoke.sh`

Après un déploiement (dev ou Docker), une fois `seed_pilot`/`loaddata prestataires`/`seed_demo_data` joués :

```bash
./smoke.sh                              # contre http://localhost:8000 (dev)
BASE=http://localhost:8090 ./smoke.sh   # contre la stack Docker
```

Vérifie en une passe : le serveur répond, les 4 comptes de démo se connectent, `/api/me/`, le cloisonnement par prestataire (Gestionnaire voit 2 incidents, DMR n'en voit qu'1), les 403 attendus (Prestataire ne peut pas modifier un incident, CS ne peut pas PATCH une action génériquement), et la validation CS dédiée — puis remet l'état à zéro tout seul (rejouable sans effet de bord).

## 8. Limitations connues (pour ne pas être surpris)

- Pas d'écran Relevés/Pièces jointes, ni de rattachement Projet↔Prestataire dans la SPA — admin ou API (§1, §5).
- Pas de traçabilité/audit trail (qui a modifié quoi, quand) malgré l'exigence du cahier des charges.
- Le PDF généré par la tâche Celery (`generate_incident_report_pdf`) n'est pas encore persisté ni envoyé nulle part — il existe seulement en mémoire au moment de l'exécution.
- Pas de limite de taille appliquée côté Django sur les pièces jointes (seulement côté nginx en Docker, voir §7.2).

## 9. Autres documents du dépôt

- **[`SCENARIO_DEMO.md`](SCENARIO_DEMO.md)** — script de démo pas à pas, avec données préparées.
- **[`TODO.md`](TODO.md)** — checklist de suivi à jour.
- **[`CLAUDE.md`](CLAUDE.md)** — conventions de code, pour quiconque contribue.
- **[`HANDOFF.md`](HANDOFF.md)** — reprise à froid du projet.
- **`docs/`** — cahier des charges d'origine (besoin métier, table de permissions détaillée).
