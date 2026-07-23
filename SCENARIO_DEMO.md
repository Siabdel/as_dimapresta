# Scénario de démo — `as_dimapresta`

*Rédigé et vérifié en conditions réelles le 2026-07-23 (navigateur headless + `curl`, stack Docker et stack dev). Durée : ~15 minutes. Public visé : commanditaire / syndic / comité de syndic — quelqu'un qui connaît le métier, pas forcément le code.*

**Message central de la démo : les permissions sont cloisonnées par rôle *et* par résidence, pas juste par un mot de passe.** C'est le point le plus vendeur de l'application à ce stade — le reste de l'interface est volontairement minimal (voir `MANUEL_UTILISATION.md` §1). Ne pas promettre plus que ce qui est montré.

---

## 0. Préparation (avant la démo, pas devant le public)

```bash
source /home/django/Depot/www/envDimaPrestaSuivi/bin/activate
cd /home/django/Depot/www/envDimaPrestaSuivi/as_dimapresta

# Backend + frontend en dev (alternative : la stack Docker, voir MANUEL_UTILISATION.md §7.2 —
# même scénario, juste remplacer localhost:8000/5173 par l'URL nginx, ex. localhost:8090)
python manage.py runserver &
cd copro/frontend && npm run dev &
cd ../..

# Données de démo : résidence pilote + comptes + 2 projets + 2 incidents + 1 action.
# Idempotent — sans risque de le rejouer juste avant de commencer.
python manage.py seed_pilot
python manage.py loaddata prestataires
python manage.py seed_demo_data
```

**Comptes de démo** (mots de passe fixes — `seed_demo_data`, jamais pour la prod) :

| Compte | Mot de passe | Rôle |
|---|---|---|
| `gestionnaire_pilote` | `Demo-2026-gest` | Gestionnaire |
| `syndic_pilote` | `Demo-2026-syndic` | Syndic |
| `cs_pilote` | `Demo-2026-cs` | CS |
| `dmr_pilote` | `Demo-2026-dmr` | Prestataire (DMR) |

**Données créées** : Résidence Pilote, avec 2 projets — « Entretien espaces verts 2026 » (DMR) et « Contrôle d'accès et vidéosurveillance 2026 » (DAMN) — et un incident sur chacun. `dmr_pilote` n'appartient qu'au premier.

Vérifier avant de commencer : `curl -o /dev/null -s -w "%{http_code}\n" http://localhost:8000/api/` doit répondre `401` (le serveur tourne), et `http://localhost:5173/` doit s'ouvrir sur l'écran de connexion.

---

## 1. Le contexte métier (1 min, à l'oral)

« L'application centralise le suivi d'incidents et de projets d'une copropriété avec 4 prestataires — jardinage (DMR), sécurité (DAMN), propreté (MPRO), piscines (MBleu) — et 4 rôles : Gestionnaire local, Syndic, Comité de Syndic, et les prestataires eux-mêmes. Chacun ne doit voir que ce qui le concerne. »

## 2. Connexion en tant que Gestionnaire (2 min)

1. Ouvrir `http://localhost:5173/`.
2. Se connecter avec `gestionnaire_pilote` / `Demo-2026-gest`.
3. **Montrer** : le tableau de bord affiche **« Incidents ouverts : 2 »**.

> Souligner : ce chiffre est déjà filtré — un Gestionnaire ne voit que les résidences auxquelles il est rattaché (ici, la Résidence Pilote).

## 3. Le détail des données, via l'admin (3 min)

La SPA ne propose qu'un compteur pour l'instant (transparence : voir `MANUEL_UTILISATION.md` §1) — le détail se gère aujourd'hui via l'admin Django, montré ici comme outil technique, pas comme écran destiné au Gestionnaire au quotidien.

1. Ouvrir `http://localhost:8000/admin/`, se connecter avec un compte superuser (`admin` / `admin1234` sur ce poste — changer avant tout partage réel de l'environnement).
2. Naviguer vers **Incidents** : montrer les 2 incidents de démo, avec leur résidence, leur projet, leur priorité, leur statut.
3. Naviguer vers **Prestataires** : montrer les 4 fiches (DMR, DAMN, MPRO, MBleu).
4. Naviguer vers **Actions** : montrer l'action « Relancer DMR par email », `validation_CS = Non`.

## 4. Le cloisonnement par prestataire — le point clé (3 min)

1. Se déconnecter de la SPA, se reconnecter avec `dmr_pilote` / `Demo-2026-dmr`.
2. **Montrer** : le tableau de bord affiche **« Incidents ouverts : 1 »** — pas 2.

> DMR ne voit que l'incident lié à son propre projet (« Pelouse non tondue... »), jamais celui de DAMN (« Caméra du hall B... »), même s'ils sont sur la même résidence. C'est vérifié automatiquement par 6 tests de régression (`IncidentCreationByPrestataireTests`) à chaque changement de code — ce n'est pas une coïncidence de démo.

3. (Optionnel, pour un public technique) Montrer la preuve côté API avec `curl` :

```bash
ACCESS_DMR=$(curl -s -X POST http://localhost:8000/api/token/ \
  -H "Content-Type: application/json" \
  -d '{"username": "dmr_pilote", "password": "Demo-2026-dmr"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['access'])")

curl -s http://localhost:8000/api/incidents/ -H "Authorization: Bearer $ACCESS_DMR" | python3 -m json.tool
# → un seul incident, celui du projet DMR
```

## 5. Un prestataire ne peut pas tout faire sur ses propres tickets (2 min)

Toujours connecté en `dmr_pilote` (API, pas la SPA — pas d'écran d'édition dans la SPA à ce stade) :

```bash
# Récupérer l'id de l'incident DMR
INC_ID=$(curl -s http://localhost:8000/api/incidents/ -H "Authorization: Bearer $ACCESS_DMR" | python3 -c "import sys,json;print(json.load(sys.stdin)[0]['id'])")

# Tentative de modification — doit échouer
curl -s -o /dev/null -w "%{http_code}\n" -X PATCH "http://localhost:8000/api/incidents/$INC_ID/" \
  -H "Authorization: Bearer $ACCESS_DMR" -H "Content-Type: application/json" \
  -d '{"titre": "Modifié par DMR"}'
# → 403
```

> Un prestataire peut *créer* un incident sur ses propres tickets, jamais le modifier ou le supprimer ensuite — conforme au cahier des charges (« Modifier incident : NON » pour ce rôle).

## 6. La validation d'une action par le Comité de Syndic (3 min)

1. Se connecter en `cs_pilote` / `Demo-2026-cs` (API).
2. Montrer qu'un CS **ne peut pas** modifier une action par la voie générique :

```bash
ACCESS_CS=$(curl -s -X POST http://localhost:8000/api/token/ \
  -H "Content-Type: application/json" \
  -d '{"username": "cs_pilote", "password": "Demo-2026-cs"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['access'])")

ACTION_ID=$(curl -s http://localhost:8000/api/actions/ -H "Authorization: Bearer $ACCESS_CS" | python3 -c "import sys,json;print(json.load(sys.stdin)[0]['id'])")

curl -s -o /dev/null -w "%{http_code}\n" -X PATCH "http://localhost:8000/api/actions/$ACTION_ID/" \
  -H "Authorization: Bearer $ACCESS_CS" -H "Content-Type: application/json" \
  -d '{"description": "Modifié par CS"}'
# → 403
```

3. Montrer qu'il **peut** en revanche valider, via l'action dédiée :

```bash
curl -s -X PATCH "http://localhost:8000/api/actions/$ACTION_ID/valider/" \
  -H "Authorization: Bearer $ACCESS_CS" -H "Content-Type: application/json" \
  -d '{"validation_CS": true}'
# → 200, validation_CS: true, date_validation renseignée
```

> C'est une distinction volontaire, corrigée après une faille identifiée en revue de code : un CS pouvait auparavant glisser d'autres champs dans le même appel que la validation. Aujourd'hui, la validation passe par un seul endpoint dédié qui n'accepte que `validation_CS`.

## 7. Le déploiement (2 min, si le public est technique)

« Tout ce qu'on vient de voir tourne aussi dans une stack Docker complète — 5 conteneurs (base de données, cache/file d'attente, application, tâches de fond, reverse proxy) — vérifiée aujourd'hui même : `docker compose up --build` démarre tout, JWT et tableau de bord fonctionnent à travers nginx exactement comme en local. » Montrer `docker compose --env-file .env.docker ps` si une instance tourne déjà.

## 8. Conclusion (1 min)

**Ce qui est prouvé aujourd'hui** : authentification JWT, permissions cloisonnées par rôle *et* par résidence *et* par prestataire, 32 tests de régression automatisés, déploiement Docker reproductible.

**Ce qui reste à construire** (à dire clairement, sans enjoliver) : la SPA ne couvre que le tableau de bord — les écrans de création/édition (incidents, projets, actions, relevés, pièces jointes) restent à écrire ; pas encore de traçabilité/audit trail. Voir `TODO.md` pour la feuille de route détaillée.

---

## Questions probables

- **« Pourquoi si peu d'écrans ? »** — Le backend (permissions, données, API) est la partie critique et elle est solide et testée ; le frontend est volontairement construit en dernier pour ne pas figer des écrans sur un modèle de données encore mouvant.
- **« C'est sécurisé ? »** — JWT avec refresh token, permissions vérifiées côté serveur à chaque requête (pas seulement côté écran), 32 tests de non-régression qui couvrent spécifiquement les tentatives d'accès non autorisé.
- **« On peut le déployer chez nous ? »** — Oui via Docker (`docker-compose.yml`), avec une réserve : pas de TLS dans la configuration actuelle, à ajouter avant toute exposition sur Internet public (voir `MANUEL_UTILISATION.md` §7.2).

## Dépannage rapide

- **`401` partout, même après connexion** : le token a expiré ou n'a pas été renvoyé — revérifier la variable `ACCESS_*` dans les commandes `curl` (elle n'est valable que quelques minutes).
- **Le tableau de bord affiche `0` au lieu de `1`/`2`** : `seed_demo_data` n'a pas été rejoué sur cette base — le relancer (idempotent, sans risque).
- **`docker compose` échoue au démarrage** : vérifier que `.env.docker` existe (`cp .env.docker.example .env.docker`) et contient un vrai `DB_PASSWORD` — voir `MANUEL_UTILISATION.md` §7.2.
