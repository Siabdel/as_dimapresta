# ROADMAP V2 — `as_dimapresta` : du squelette au produit

*Plan de développement dérivé de [`RAPPORT_ANALYSE_CRITIQUE_V2.md`](RAPPORT_ANALYSE_CRITIQUE_V2.md). Complète (ne remplace pas) [`TODO.md`](TODO.md), qui reste la checklist des correctifs de démarrage. Ici : les phases pour transformer `copro` en produit livrable — architecture, admin réel, contrats API, moteur de rapports/stats, frontend complet. Mis à jour le 2026-07-22.*

Chaque phase liste un objectif, une checklist, un effort indicatif (S = quelques heures, M = 1-2 jours, L = 3+ jours) et ses dépendances. **Ne pas paralléliser une phase avec une dépendance non cochée.**

---

## Phase 0 — Sécurité et décisions produit (bloquant, avant tout le reste)

*Fermée le 2026-07-22.*

Objectif : fermer les trous de permission actifs et trancher les questions ouvertes avant qu'elles ne deviennent des migrations coûteuses.

- [x] **Corriger l'élévation de privilège CS sur `Action`** (`views.py:67-71`) : remplacé le `PATCH` générique conditionné par `'validation_CS' in request.data` par une action DRF dédiée `PATCH /api/actions/{id}/valider/` (`ActionValidationSerializer`, seul `validation_CS` en écriture), avec `permission_classes=[IsCS | IsGestionnaireOrSyndic]`. Le `PATCH`/`PUT` générique reste réservé à `IsGestionnaireOrSyndic` sans exception (`validation_CS`/`date_validation` passés en lecture seule dans `ActionSerializer`). 2 tests de régression.
- [x] **Restreindre l'écriture sur `IncidentViewSet`** : `get_permissions()` renvoie `IsGestionnaireOrSyndic` pour `update`/`partial_update`/`destroy`. Couvre à la fois Prestataire et CS (trou élargi identifié dans le rapport). 6 tests de régression (`IncidentWritePermissionTests`).
- [x] **Multi-résidence tranché par le commanditaire : oui, dès maintenant.** Modèle `Residence` créé (FK requise sur `Projet`/`Incident`, M2M `utilisateurs`), querysets de `Projet`/`Incident`/`Action`/`Releve` scopés en plus par résidence pour les rôles internes. Détail : [`TODO.md`](TODO.md) §4bis. 4 tests de régression.
- [x] **Syndic/Relevés tranché par le commanditaire** : les deux restent autorisés (`ReleveViewSet` inchangé, `IsGestionnaireOrSyndic`) — le Syndic peut se substituer au Gestionnaire local, aucun changement de code nécessaire.
- [x] Créer un superuser — `admin`/`admin1234` (dev local uniquement, **à changer avant tout partage de l'environnement**).
- [x] Ajouter les routes JWT (`TokenObtainPairView`/`TokenRefreshView` de `rest_framework_simplejwt`) dans `as_dimapresta/urls.py` sous `/api/token/` et `/api/token/refresh/` — vérifié en conditions réelles (`runserver` + `curl`, 200/200).
- [x] Créer les 4 groupes Django (`Prestataire`, `Gestionnaire`, `Syndic`, `CS`) via `python manage.py seed_groups` (`copro/management/commands/seed_groups.py`).
- [x] *(Bonus hors checklist initiale)* `copro/admin.py` renseigné pour les 7 modèles (dont le nouveau `Residence`) — nécessaire pour peupler `Residence.utilisateurs` et créer les fiches réelles.
- [x] Premier commit git.

**Dépendances** : aucune — c'est le point de départ de tout le reste.

---

## Phase 1 — Admin Django réel

Objectif : pouvoir inspecter/créer les données sans passer par le shell ou l'API brute.

- [x] *(Fait en Phase 0, le 2026-07-22)* Enregistrer les 7 modèles (dont `Residence`) dans `copro/admin.py` avec `list_display`/`list_filter`/`search_fields` de base.
- [ ] `PrestataireAdmin` avec inline `Projet` (`TabularInline`) pour voir en un coup d'œil les contrats d'une société.
- [ ] `ActionAdmin`/`IncidentAdmin` avec inline `PieceJointe` (via `GenericTabularInline` de `django.contrib.contenttypes.admin`).
- [ ] Créer la/les fiches `Residence` réelle(s) et y rattacher (`filter_horizontal` déjà en place dans `ResidenceAdmin`) les comptes Gestionnaire/Syndic/CS existants — sans ça, ces rôles voient un queryset vide partout (voir `TODO.md` §4bis).
- [ ] Créer les 4 fiches `Prestataire` réelles (DMR/jardinage, DAMN/sécurité, MPRO/propreté, MBleu/piscines) — via l'admin, ou une fixture `copro/fixtures/prestataires.json` + `loaddata` (préférable : reproductible sur tout nouvel environnement).

**Effort** : M. **Dépendances** : Phase 0 (superuser) — fermée.

---

## Phase 2 — Contrats API (nettoyage + endpoints manquants)

Objectif : un contrat backend stable, documenté, et qui expose ce dont le frontend a réellement besoin.

- [ ] `DEFAULT_PAGINATION_CLASS` (`PageNumberPagination`, `PAGE_SIZE` raisonnable, ex. 25) dans `REST_FRAMEWORK` (`settings.py`).
- [ ] Installer `django-filter`, l'ajouter à `INSTALLED_APPS`, et déclarer `filter_backends = [DjangoFilterBackend, filters.SearchFilter]` explicitement sur chaque ViewSet qui déclare `filterset_fields`/`search_fields` (pas seulement `ProjetViewSet` — étendre à `IncidentViewSet` par `statut`/`priorite`/`projet`).
- [ ] Ajouter un endpoint stats agrégées, ex. `GET /api/stats/dashboard/` (une `APIView` ou une action `@action(detail=False)` sur un ViewSet dédié) qui renvoie `{incidents_ouverts, actions_en_retard, projets_en_cours}` calculés côté serveur (`Incident.objects.filter(statut='ouvert').count()`, `Action.objects.filter(statut__in=['a_faire','en_cours'], echeance__lt=timezone.now().date()).count()`, etc.) — scope le résultat par rôle comme les autres querysets (un Prestataire ne voit que ses propres chiffres).
- [ ] Corriger `Action.clean()` : importer `ValidationError` (`from django.core.exceptions import ValidationError` dans `models.py`) et appeler la règle XOR incident/projet depuis `ActionSerializer.validate()` (pas seulement `Model.clean()`, jamais déclenché par DRF).
- [ ] `GenericUploadView` : remplacer le `except:` nu (`views.py:129`) par `except ObjectDoesNotExist:` ciblé.
- [ ] Installer `drf-spectacular`, l'ajouter à `INSTALLED_APPS`, exposer `/api/schema/` et `/api/docs/` — donne un contrat lisible sans lire le code.
- [ ] (Optionnel, faible urgence vu le volume actuel) Uniformiser les timestamps (`date_creation`/`date_modification` → `created_at`/`updated_at` sur `Incident`) — migration simple mais casse un contrat existant si un client externe est déjà branché ; à faire tôt plutôt que jamais, tant que rien ne dépend encore du nom actuel.

**Effort** : M-L. **Dépendances** : Phase 0.

---

## Phase 3 — Modèle métier manquant

Objectif : combler les trous fonctionnels identifiés (traçabilité, fil d'actualité, KPIs).

- [ ] **Modèle `Commentaire`/`Evenement` générique** (même pattern `GenericForeignKey` que `PieceJointe`) : `content_type`/`object_id`, `auteur`, `texte`, `created_at`, éventuellement `type_evenement` (commentaire / changement de statut / upload) pour unifier le fil d'actualité d'un Projet/Incident/Action. Endpoint `GET /api/{model}/{id}/timeline/` qui fusionne commentaires + pièces jointes + changements de statut par ordre chronologique.
- [ ] **Audit trail** : soit `django-simple-history` (rapide à intégrer, gère automatiquement les diffs par modèle), soit un modèle `LogEntry` custom si le besoin est plus spécifique (qui/quoi/ancienne valeur/nouvelle valeur) — trancher selon si le besoin dépasse le simple historique de champs (ex. traçabilité d'actions de permission).
- [ ] **Indicateurs contractuels structurés** : si confirmé nécessaire (dépend de la réponse du commanditaire), remplacer/compléter `Releve.commentaire` (texte libre) par des champs structurés optionnels (`valeur_numerique`, `unite`) pour permettre l'agrégation (« nb interventions ce trimestre », « % surface traitée ») sans parser du texte.
- [ ] Notification Celery : email au Gestionnaire/Syndic à la création d'un incident `priorite='critique'`, et rappel à J-2 d'une `Action.echeance` non terminée (nécessite d'activer `django-celery-beat` dans `INSTALLED_APPS`, déjà installé mais pas activé).

**Effort** : L. **Dépendances** : Phase 0 — fermée, y compris la décision multi-résidence (modèle `Residence` déjà en place), ce qui simplifie la conception de `Commentaire`/`LogEntry` génériques ci-dessus.

---

## Phase 4 — Moteur de rapports & stats

Objectif : répondre à « Rapports & compte rendu : génération de synthèses par prestataire, par période, ou par type d'incident » (premier prompt §3).

- [ ] Avant tout, faire les agrégations simples en **ORM pur** (`annotate`/`aggregate`/`Count`/`Avg` par `prestataire`/`periode`/`type` d'incident) exposées via l'endpoint stats de la Phase 2 — suffisant pour la majorité des besoins d'un dashboard.
- [ ] **Introduire Pandas seulement si un besoin réel de rapport tabulaire/pivot apparaît** (ex. « export Excel : lignes = prestataires, colonnes = mois, valeurs = nb interventions ») — ce type de pivot est fastidieux en ORM pur mais trivial avec `pandas.DataFrame.pivot_table` depuis un `queryset.values(...)`. Ne pas ajouter la dépendance avant d'avoir un rapport concret qui le justifie (cf. arbitrage C vs A du rapport : ne pas sur-outiller par anticipation).
- [ ] Persister le PDF de `generate_incident_report_pdf` (`copro/tasks.py`) comme `PieceJointe` rattachée au Projet/Incident concerné, au lieu de renvoyer les octets bruts en résultat Celery — cohérent avec le pattern générique déjà en place.
- [ ] Endpoint `POST /api/export-pdf/` (prévu par le cahier des charges, absent aujourd'hui) qui déclenche la tâche Celery et renvoie l'identifiant de tâche (ou la `PieceJointe` une fois prête, selon le pattern synchrone/asynchrone retenu).
- [ ] Si export Excel confirmé nécessaire : `openpyxl`/`pandas.ExcelWriter`, même logique de persistance en `PieceJointe`.

**Effort** : M (ORM) à L (si Pandas + export Excel). **Dépendances** : Phase 2 (endpoint stats), Phase 3 (si le rapport doit inclure les commentaires/timeline).

---

## Phase 5 — Frontend complet

Objectif : sortir du Dashboard à une seule carte, couvrir les écrans du cahier des charges (§Frontend).

- [ ] **Authentification SPA** : écran de connexion, intercepteur axios (attache le token JWT), refresh automatique sur 401 — bloqué tant que la Phase 0 (routes JWT) n'est pas faite.
- [ ] **`vue-router`** dès que le 2e écran est écrit (déjà dû — un seul écran existe).
- [ ] **Composants réutilisables minimum viables** (pas de design system complet, cf. arbitrage UI vs C du rapport) : `StatCard.vue`, `StatusBadge.vue` (mapping couleur cohérent pour `statut`/`priorite`), `DataTable.vue` (tri/pagination générique), `ConfirmModal.vue`, `Toast.vue` (retour d'erreur, aujourd'hui absent).
- [ ] **Dashboard réel** : consommer l'endpoint stats de la Phase 2 (pas un `computed` client-side sur la liste complète des incidents), afficher les 3 stats promises (incidents ouverts / actions en retard / projets en cours), gérer `loading`/erreur visuellement.
- [ ] **Liste Projets** (filtre par `type` annuel/ponctuel), **Détail Projet** avec onglets Incidents/Actions/Relevés, **formulaire de création** Incident/Action, **upload de pièce jointe** avec sélection du niveau (Projet/Incident/Action) — tout ce périmètre est aujourd'hui inexistant côté frontend.
- [ ] Store Pinia par ressource (suivre le pattern `incidentStore.js` déjà en place) pour `Projet`/`Action`/`Releve` — avec gestion d'erreur (`try/catch`) cette fois.

**Effort** : L. **Dépendances** : Phase 0 (JWT), Phase 2 (endpoint stats).

---

## Phase 6 — Hardening & déploiement

Objectif : passer d'un projet qui tourne en local à un projet déployable et observable.

- [ ] Configuration `LOGGING` dans `settings.py` (niveau, format, fichier ou stdout structuré).
- [ ] Limite de taille sur `PieceJointe.fichier` (20 Mo par défaut, cahier des charges §4) — via `DATA_UPLOAD_MAX_MEMORY_SIZE` + validation explicite dans le serializer.
- [ ] Étendre les tests : `Releve`, `PieceJointe`/upload générique, `ProjetViewSet` (statut HTTP par rôle, scoping), et un test de non-régression pour chaque finding P0/P1 de ce rapport (notamment l'élévation de privilège CS).
- [ ] `CORS_ALLOW_ALL_ORIGINS=False` documenté comme obligatoire en prod dans `.env.example` (déjà pilotable, juste à rappeler explicitement à la mise en prod).
- [ ] Dockerisation (nginx → gunicorn → PostgreSQL + Redis, cohérent avec les projets frères sur cette machine).
- [ ] CI minimale (`manage.py check` + `manage.py test` + lint frontend) avant tout merge.

**Effort** : L. **Dépendances** : toutes les phases précédentes pour avoir quelque chose de substantiel à tester/déployer.

---

## Vue d'ensemble

```
Phase 0 (sécurité + décisions)  ──┬──► Phase 1 (admin)
                                   ├──► Phase 2 (contrats API) ──┬──► Phase 4 (rapports/stats)
                                   │                              └──► Phase 5 (frontend)
                                   └──► Phase 3 (modèle métier) ──────► Phase 4/5
                                                                          │
                                                                          ▼
                                                                    Phase 6 (hardening/déploiement)
```

Phase 0 est un prérequis dur et doit être traitée en premier dans son intégralité (sécurité active + décisions produit qui influencent la modélisation des phases suivantes). Phases 1/2/3 peuvent avancer en parallèle une fois Phase 0 fermée. Phase 4 et 5 dépendent de Phase 2 (endpoint stats) et partiellement de Phase 3. Phase 6 ferme la marche.
