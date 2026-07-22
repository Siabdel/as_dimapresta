# RAPPORT — Analyse critique multi-experts de `copro` (2 rounds)

*Rédigé le 2026-07-22. Complète [`RAPPORT_ETAT_DES_LIEUX.md`](RAPPORT_ETAT_DES_LIEUX.md) (audit bug-par-bug de démarrage, déjà corrigé) — ce document part du principe que le squelette tourne (`manage.py check` ✅, 14 tests ✅) et évalue si `copro` est prêt à devenir un vrai produit : architecture, design, dashboard, admin, rapports/stats, endpoints API, moteur de reporting.*

## Méthode

Panel à 7 angles, 2 rounds :
- **Round 1** — chaque expert audite indépendamment son domaine sur le code réel (pas sur la doc).
- **Round 2** — contre-examen : les experts challengent les findings des autres, arbitrent les désaccords, et on en sort une liste de priorité unique (fusionnée avec les points déjà connus dans `TODO.md`, sans les dupliquer).

| Rôle | Angle |
|---|---|
| **C** | CEO / Stratégie — valeur business, priorisation, ne pas sur-ingénierer |
| **A** | Architecte logiciel — structure, couches, dette, extensibilité |
| **D** | Expert Django/ORM — modèles, requêtes, migrations, perf |
| **E** | Lead Dev Engineering — qualité, sécurité, observabilité, DX |
| **M** | Expert modélisation métier — fidélité au cahier des charges, trous fonctionnels |
| **CA** | CEO Architecte — contrats API/backend (stabilité, cohérence, sécurité des endpoints) |
| **UI** | Design Engineer — composants réutilisables, UX du dashboard/frontend |

## Ce qui est déjà solide (ne pas repartir de zéro dans la tête)

Les 6 modèles collent au cahier des charges, les permissions CS/Gestionnaire/Syndic/Prestataire sont conformes et testées (14/14), l'environnement est propre (`.env`, `.gitignore`, statics/media), le frontend est un vrai projet Vite (pas un mock), et le code mort a été nettoylé. Le travail ci-dessous part de cette base saine — ce n'est pas une remise en cause du travail du 2026-07-22, c'est l'étape suivante : passer du squelette qui démarre au produit livrable.

---

## Round 1 — Audit indépendant par expertise

### C — CEO / Stratégie

- Le produit sert 4 prestataires + un syndic/CS/gestionnaire sur **une seule résidence**. Avant d'investir dans du reporting avancé ou un design system, il faut trancher l'question ouverte n°4 du cahier des charges (« multi-résidence ? ») — elle conditionne si `Prestataire`/`Projet` doivent être rattachés à une entité `Copropriete` dès maintenant ou plus tard. Ne pas la trancher = risque de migration lourde si la réponse arrive après que 50 lignes de code supposent un site unique.
- Il n'existe **aucun superuser, aucun admin fonctionnel** — concrètement, personne ne peut aujourd'hui créer les 4 fiches Prestataire (DMR/DAMN/MPRO/MBleu) ni un compte gestionnaire sans passer par le shell Django. C'est bloquant pour toute démo ou recette utilisateur, pas juste une note de bas de page.
- Le dashboard actuel affiche une seule carte statique (« Incidents ouverts ») — il ne représente pas encore la valeur vendue au client (« vue d'ensemble incidents ouverts / actions en retard / projets en cours », cahier des charges §Frontend). Tant que ce n'est pas fait, il n'y a rien à montrer à un syndic.
- Zéro commit git à ce jour sur un projet qui a déjà eu 5 sessions de correctifs — risque de perte de travail réel, pas hypothétique.

### A — Architecte logiciel

- Toute la logique métier vit dans les `ViewSet` (`perform_create`, `perform_update`, `get_permissions`) — pas de service layer. Ça reste lisible tant qu'il y a 5 modèles, mais la règle de validation `Action.incident` XOR `Action.projet` (censée vivre dans `Action.clean()`) **n'est appelée nulle part** (ni par le serializer, ni par un `save()` custom) — elle est actuellement un mort-code qui donne une fausse impression de sécurité de la donnée.
- Aucune trace/audit trail alors que c'est une **exigence non-fonctionnelle explicite** du cahier des charges (« chaque modification doit être loguée : utilisateur, date, ancienne/nouvelle valeur »). Ce n'est pas une fonctionnalité optionnelle à ajouter plus tard, c'est un manquement direct à un besoin déjà validé.
- Aucun modèle ne porte le « fil d'actualité / historique des commentaires » pourtant demandé explicitement (§3 du premier prompt : *« Suivi chronologique : fil d'actualité/historique des commentaires, changements de statut, fichiers uploadés »*). `PieceJointe` couvre les fichiers, rien ne couvre les commentaires/événements. C'est un trou de modélisation, pas un trou de code.
- `copro/tasks.py::generate_incident_report_pdf` retourne les octets bruts d'un PDF comme résultat de tâche Celery — ils finissent sérialisés dans Redis (result backend) sans jamais être exploités ni persistés. Ce n'est reliée à aucun endpoint qui le déclenche ni ne le récupère : la tâche existe mais n'est *câblée* nulle part (pas dans `views.py`, pas dans `urls.py`).
- Aucune app Django autre que `copro` — correct pour l'instant (cf. CLAUDE.md), mais `copro/views.py` mélange déjà 5 ViewSets + 1 APIView dans un seul fichier de 140 lignes ; à surveiller dès qu'un moteur de reporting (Pandas) ou un audit trail s'ajoute, avant que le fichier ne devienne un fourre-tout.

### D — Expert Django/ORM

- **Aucune pagination configurée** (`REST_FRAMEWORK` dans `settings.py:99-106` ne définit pas `DEFAULT_PAGINATION_CLASS`) : `GET /api/incidents/` renverra un jour *tous* les incidents de la résidence en une seule réponse JSON. Avec 4 prestataires × plusieurs années d'historique, ça grossit vite et lentement.
- **`filterset_fields`/`search_fields` sur `ProjetViewSet` (`copro/views.py:18-19`) ne font strictement rien** aujourd'hui, et pas seulement pour la raison déjà notée dans `TODO.md` (P1-8, `django-filter` absent) : même `django-filter` installé, il manque `filter_backends = [DjangoFilterBackend, filters.SearchFilter]` sur la classe (ou `DEFAULT_FILTER_BACKENDS` global dans `settings.py`) pour que ces attributs soient jamais lus par DRF. L'import `filters` en tête de fichier (`views.py:2`) est mort — il n'est câblé à aucun backend.
- **N+1 systématique** : aucun `select_related`/`prefetch_related` dans les `get_queryset()` (`IncidentViewSet`, `ActionViewSet`), alors que chaque incident sérialisé va chercher `projet`, et chaque action `incident`/`projet`/`responsable` — un `GET /api/incidents/?` avec 50 incidents = ~150 requêtes SQL. Pas critique au volume actuel, mais autant le corriger pendant que le pattern `get_queryset()` est encore simple à modifier.
- **Incohérence de nommage des timestamps** : `Incident.date_creation`/`date_modification` (`models.py:61-62`) contre `created_at` partout ailleurs (`Prestataire`, `Projet`, `Action`, `Releve`, `PieceJointe`). Détail en apparence, mais ça complique tout endpoint générique de tri/reporting cross-modèle (« trier par date de création » n'a pas un nom uniforme).
- **Pas d'index explicite** sur les FK les plus filtrées (`Incident.projet`, `Action.incident`/`projet`, `Projet.prestataire`) — Django indexe les FK par défaut, donc ce n'est pas un bug, mais `Meta.ordering` n'existe que sur `Releve` ; `Incident`/`Action` n'ont pas d'ordre par défaut, ce qui donne un ordre non déterministe en pagination (bug latent le jour où la pagination sera ajoutée).
- `ValidationError` toujours pas importé dans `models.py` malgré son usage (`Action.clean()`, ligne 86/88) — **`P1-1` déjà connu dans `TODO.md`**, confirmé toujours présent, je ne le re-liste que pour mémoire (pas un nouveau finding).

### E — Lead Dev Engineering

- **Trou de sécurité réel, pas encore documenté** (voir aussi CA ci-dessous pour le détail contractuel) : `ActionViewSet.get_permissions()` (`views.py:62-71`) accorde `(IsCS | IsGestionnaireOrSyndic)()` — donc un accès en écriture complet à l'objet — dès que `'validation_CS'` est présent dans le body, **sans vérifier que c'est le seul champ modifié**. Un CS peut donc envoyer `{"validation_CS": true, "description": "...", "responsable": ..., "echeance": ...}` en une seule requête PATCH et modifier des champs que le cahier des charges ne lui autorise pas à toucher (seule la validation est prévue pour CS). Aucun test ne couvre ce cas (`test_prestataire_cannot_update_other_fields` teste Prestataire seul, sans `validation_CS`).
- **`GenericUploadView.post` (`views.py:127-130`) utilise un `except:` nu** — masque toute erreur (y compris de programmation) derrière un `404 Objet non trouvé` générique. Anti-pattern classique qui rend le debug production impossible et peut cacher de vraies pannes (DB down, etc.).
- **Aucune configuration `LOGGING`** dans `settings.py` — en prod, toute exception non gérée finit dans les logs par défaut de Django (souvent perdus derrière un reverse proxy) sans structuration ni niveau configuré.
- **Aucune limite de taille** sur `PieceJointe.fichier` (le cahier des charges propose 20 Mo par défaut, §4) — un upload de plusieurs Go passera aujourd'hui sans broncher côté serveur.
- `CORS_ALLOW_ALL_ORIGINS` par défaut `True` (`settings.py:109`) — acceptable en dev (et déjà piloté par `.env`), mais aucun rappel dans le code pour forcer `False` en prod ; à vérifier explicitement à la mise en prod (pas un bug aujourd'hui, un risque de config oubliée demain).
- Couverture de tests réelle : 14 tests, tous concentrés sur validation CS + `Prestataire` + création d'incident. **Rien sur `Releve`, `PieceJointe`, l'upload générique, ni sur `ProjetViewSet`** — déjà noté dans `TODO.md`, confirmé.
- Pas de CI (aucun `.github/workflows`, aucun hook pre-commit) — chaque régression future ne sera détectée qu'à l'exécution manuelle de `manage.py test`.

### M — Expert modélisation métier

- **Pas de modèle `Commentaire`/événement générique** : le cahier des charges demande un « fil d'actualité » sur Projet/Incident/Action (changements de statut, commentaires, uploads) — aujourd'hui, seul le fichier a un point d'ancrage générique (`PieceJointe`). Rien ne raconte l'historique d'un incident au-delà de son état courant. C'est le manque fonctionnel le plus visible pour un CS qui veut comprendre « qu'est-ce qui s'est passé sur ce ticket ».
- **Pas de structure pour les indicateurs/KPIs contractuels** : le premier prompt (§6, ligne « Objectifs définis par contrat ») demande de pouvoir suivre des KPIs (% surface tondue, nb interventions sécurité). `Releve.commentaire` est un `TextField` libre — impossible d'agréger « combien d'interventions ce trimestre » sans parser du texte.
- **`Prestataire.utilisateur` en `OneToOneField`** (`models.py:19-21`) : un compte = une société. Correct pour le MVP (4 sociétés, vraisemblablement peu de comptes chacune), mais c'est une décision qui coûtera une migration non triviale si un jour DMR a 2 employés avec des comptes séparés — déjà noté dans `TODO.md`, je confirme que rien dans le code actuel ne prépare la transition (pas de table intermédiaire).
- **Écart cahier des charges non tranché, nouveau** : le cahier des charges §2 dit *« Saisie des relevés : uniquement le Gestionnaire local »*, mais `ReleveViewSet.permission_classes = [IsGestionnaireOrSyndic]` (`views.py:96`) autorise aussi le Syndic à saisir des relevés. Peut-être un choix voulu (le Syndic peut se substituer), mais **le code tranche silencieusement une ambiguïté du cahier des charges** — exactement le pattern qui a produit le bug P1-5 avant correction. À signaler au commanditaire, pas à corriger unilatéralement.
- Aucun modèle ne porte la notion de « résidence/copropriété » — tout suppose un site unique. Cf. finding de C ci-dessus : c'est un choix de modélisation qui doit être confirmé, pas juste une extension future gratuite.

### CA — CEO Architecte (contrats backend)

- **`fields = '__all__'`** sur les 5 serializers (`serializers.py`) : pratique pour aller vite, dangereux pour la stabilité d'un contrat API — tout nouveau champ ajouté à un modèle est exposé automatiquement (bonne ou mauvaise idée selon le champ), et aucune vue d'ensemble du contrat n'existe sans lire les modèles. À date, pas un bug, mais un choix qui empêche de savoir ce qu'un consommateur externe (le futur frontend, ou un tiers) peut réellement attendre de stable.
- **Confirmation du trou de sécurité relevé par E** : `get_permissions()` (`views.py:67-68`) décide de la permission **en inspectant le contenu du payload** (`'validation_CS' in self.request.data`) plutôt que l'action ou un champ dédié de l'URL. C'est un design de contrat fragile : la permission effective d'une requête PATCH dépend de ce que le client choisit d'envoyer, pas de ce qu'il a le droit de faire. La bonne pratique DRF ici est une action dédiée (`@action(detail=True, methods=['patch']) def valider(self, request, pk)`) avec sa propre permission, plutôt qu'un `PATCH` générique dont le comportement change selon les clés du body.
- **Pas d'endpoint de stats/dashboard** (`/api/stats/` ou équivalent) — le frontend n'a aucun moyen d'obtenir « incidents ouverts / actions en retard / projets en cours » agrégés côté serveur ; il devra soit tout rapatrier et compter côté client (ne passera pas à l'échelle, expose des données à des rôles qui ne devraient voir qu'un total), soit rester à l'état actuel (une seule carte statique).
- **Pas de versionnage d'API** (`path('api/', ...)`, pas `api/v1/`) — anodin à 5 endpoints, mais coûte zéro à corriger maintenant et beaucoup plus tard si un client mobile ou un intégrateur externe arrive.
- **Aucun schéma/documentation d'API** (`drf-spectacular` absent de `requirements.txt`) — sans lui, chaque évolution de contrat se découvre en lisant le code, pas une doc.
- **`PATCH`/`DELETE` incident non restreint** (rappel du trou déjà documenté dans `TODO.md`) — mais **le trou est plus large que documenté** : `IncidentViewSet` n'a que `IsAuthenticated` (`views.py:24`) comme `permission_classes`, donc ce n'est pas seulement un Prestataire qui peut modifier/supprimer l'incident d'un autre — **CS aussi**, alors que la table du cahier des charges (§3) dit « Modifier incident : NON » pour CS également, pas seulement pour Prestataire. Le `get_queryset()` élargit la visibilité de CS à tout (« voit tout », `views.py:32-33`) sans jamais restreindre l'écriture derrière.

### UI — Design Engineer

- Le dashboard (`Dashboard.vue`) affiche une carte unique câblée en dur, avec un commentaire `<!-- autres stats -->` (`Dashboard.vue:13`) à la place du reste — aucune des stats promises par le cahier des charges (actions en retard, projets en cours) n'existe même en placeholder visuel.
- **`store.loading` est suivi dans le state (`incidentStore.js:8`) mais jamais lu dans le template** — aucun état de chargement visible ; l'utilisateur voit un `0` pendant le fetch puis le vrai nombre, sans transition.
- **Aucune gestion d'erreur** ni dans le store (`fetchIncidents`/`createIncident` n'ont pas de `try/catch`, `incidentStore.js:11-20`) ni dans le composant — un 401 (attendu tant que JWT n'existe pas côté axios, cf. skill) plantera silencieusement une promesse rejetée, sans aucun retour visuel à l'utilisateur.
- **Zéro composant réutilisable** : pas de `StatCard`, `StatusBadge` (pour `statut`/`priorite` — des champs métier centraux qui mériteraient un code couleur cohérent), `DataTable`, `Modal`, `Toast`. Le premier écran suivant (liste Projets, ou détail Incident) repartira de zéro faute de brique de base.
- Pas de routeur (`vue-router`) — attendu, un seul écran existe (cf. skill), mais ça veut dire qu'il n'existe aujourd'hui aucune vue de connexion (login), aucune liste de Projets/Actions/Relevés, aucun détail d'incident avec les onglets demandés par le cahier des charges (« Détail Projet : onglets Incidents/Actions/Relevés »).
- Aucune considération d'accessibilité (labels, contrastes, navigation clavier) ni de responsive au-delà de la grille Bootstrap par défaut — pas anormal à ce stade (un seul écran), mais à cadrer avant que 5 écrans de plus soient posés sur la même base.

---

## Round 2 — Contre-examen critique & arbitrage

### C vs A — Audit trail et multi-résidence : lequel d'abord, lequel maintenant ?

**A** voudrait un audit trail générique (type `django-simple-history` ou table `LogEntry` custom) ET un modèle `Copropriete` dès maintenant pour ne pas re-modéliser plus tard. **C** pousse en arrière : l'audit trail est une **exigence contractuelle déjà validée** (non négociable, doit rentrer dans le prochain lot de travail) ; le multi-résidence est une **question ouverte non tranchée** avec le commanditaire (cahier des charges §9) — construire dessus maintenant serait deviner un besoin non confirmé.
**Arbitrage retenu** : audit trail → priorité haute, à faire. Multi-résidence → **poser la question au commanditaire avant d'écrire une ligne de code**, ne pas la trancher silencieusement (voir Roadmap, Phase 0).

### M vs UI — Commentaire/Timeline générique vs composants dashboard : qui bloque qui ?

**M** défend que sans modèle `Commentaire`/événement, le futur composant "fil d'actualité" du frontend (`UI`) n'a rien à consommer — donc le backend doit sortir en premier. **UI** est d'accord mais signale qu'un dashboard minimal utile (stats agrégées) ne dépend pas de ce modèle et peut sortir en parallèle sans l'attendre.
**Arbitrage retenu** : le modèle `Commentaire` (générique, même pattern que `PieceJointe`) passe avant l'écran "fil d'actualité", mais **le dashboard de stats n'attend pas** — chantiers parallèles, pas séquentiels.

### D vs C — Pagination/N+1 : urgence réelle ou prématuré ?

**D** signale l'absence de pagination comme un risque de croissance non bornée des réponses. **C** objecte : une résidence, 4 prestataires, quelques centaines d'incidents/an — le volume réel est petit, optimiser les requêtes maintenant serait prématuré.
**Arbitrage retenu** : **la pagination reste à ajouter dès maintenant** (coût quasi nul : un paramètre dans `settings.py`, protège aussi contre un export accidentel de toute la table) ; **l'optimisation N+1** (`select_related`/`prefetch_related`) est reportée tant qu'aucune lenteur n'est mesurée — corriger `filterset_fields`/`search_fields` en même temps que la pagination puisque c'est le même chantier (config DRF globale).

### CA/E vs tout le monde — la fuite de permission `validation_CS` passe devant tout

Aucun désaccord ici : **A**, **D**, **M** et **UI** confirment tous que ce finding (CA/E, Round 1) est plus grave que le trou déjà connu et documenté (`PATCH`/`DELETE` incident par Prestataire, `TODO.md`) — celui-là est une **absence** de restriction (facile à comprendre, déjà tracké) ; celui-ci est une **élévation de privilège active** exploitable par un rôle interne légitime (CS) pour modifier des champs qu'il ne devrait pas toucher, en piggybackant sur un payload de validation. Sévérité maximale, à corriger avant tout le reste du round 2.

### UI vs C — Design system complet vs composants minimum viables

**UI** proposerait volontiers une bibliothèque de composants complète (design tokens, thème, Storybook). **C** tranche : 4 sociétés prestataires + une poignée d'utilisateurs internes ne justifient pas un design system — 4 à 5 composants réutilisables bien faits (`StatCard`, `StatusBadge`, `DataTable`, `ConfirmModal`, `Toast`) suffisent pour industrialiser les écrans à venir sans sur-investir.
**Arbitrage retenu** : composants minimum viables, pas de design system formel.

---

## Verdict consolidé — priorité fusionnée (connu + nouveau)

| # | Finding | Sévérité | Nouveau ou déjà connu | Domaine | Statut |
|---|---|---|---|---|---|
| 1 | Élévation de privilège CS via `validation_CS` + champs additionnels dans le même PATCH (`views.py:67-71,86-91`) | **P0** | **Nouveau** (ce rapport) | Sécurité / contrat API | ✅ **Corrigé le 2026-07-22** — action dédiée `valider`, `validation_CS` en lecture seule ailleurs |
| 2 | `IncidentViewSet` : PATCH/DELETE non restreint touche aussi CS, pas seulement Prestataire (`views.py:24,32-33`) | **P0** | Connu (élargi par ce rapport) | Permissions | ✅ **Corrigé le 2026-07-22** — `IsGestionnaireOrSyndic` sur update/partial_update/destroy |
| 3 | Aucune route JWT (`/api/token/`) | **P0** | Connu (`TODO.md` §5) | Auth | ✅ **Corrigé le 2026-07-22** — vérifié en conditions réelles |
| 4 | Aucun superuser / `admin.py` vide | **P0** | Connu (`TODO.md` §2) | Ops/Admin | ✅ **Corrigé le 2026-07-22** — superuser dev + 7 modèles enregistrés |
| 5 | `ValidationError` non importé + `Action.clean()` jamais appelé par le serializer | **P1** | Connu (`TODO.md` P1-1) | Intégrité des données | — |
| 6 | Pas d'audit trail (exigence non-fonctionnelle explicite non satisfaite) | **P1** | Connu (`TODO.md` §7), confirmé structurant | Modélisation | — |
| 7 | Pas de modèle `Commentaire`/événement générique (fil d'actualité) | **P1** | **Nouveau** | Modélisation | — |
| 8 | Pagination absente + `filterset_fields`/`search_fields` inactifs (manque aussi `filter_backends`, pas seulement `django-filter`) | **P1** | Connu + précisé | Django/ORM | — |
| 9 | Pas d'endpoint stats/dashboard agrégé | **P1** | **Nouveau** | Contrat API | — |
| 10 | `GenericUploadView` : `except:` nu masque les erreurs | **P1** | **Nouveau** | Qualité/Sécurité | — |
| 11 | Écart cahier des charges non tranché : Syndic peut saisir des relevés alors que §2 dit « uniquement Gestionnaire local » | **P1** | **Nouveau** | Modélisation métier | ✅ **Tranché le 2026-07-22** — les deux restent autorisés (le Syndic peut se substituer au Gestionnaire local), aucun changement de code |
| 12 | Frontend : pas de gestion d'erreur/chargement, dashboard à une seule carte | **P1** | Connu + précisé | Frontend/UX | — |
| 13 | Pas de limite de taille sur `PieceJointe.fichier` | **P2** | Connu (`TODO.md` §6) | Sécurité | — |
| 14 | Incohérence nommage timestamps (`date_creation` vs `created_at`) | **P2** | **Nouveau** | Cohérence API | — |
| 15 | Pas de `LOGGING` configuré | **P2** | **Nouveau** | Observabilité | — |
| 16 | Pas de versionnage ni de schéma API (`drf-spectacular`) | **P2** | **Nouveau** | Contrat API | — |
| 17 | Décision multi-résidence non tranchée avec le commanditaire | **P2** (bloquant seulement si tranché plus tard dans le mauvais sens) | **Nouveau** | Stratégie | ✅ **Tranché le 2026-07-22** — oui, dès maintenant ; modèle `Residence` implémenté |
| 18 | N+1 sur `Incident`/`Action` (pas de `select_related`) | **P3** (reporté, volume trop faible aujourd'hui) | **Nouveau** | Perf | — |
| 19 | Zéro commit git | **P0 process** (indépendant de la sévérité technique) | Connu (`TODO.md` §6) | Hygiène | ⏳ en attente d'un accord explicite |

Le détail actionnable de chaque point (qui fait quoi, dans quel ordre) est dans **[`ROADMAP_V2.md`](ROADMAP_V2.md)**.
