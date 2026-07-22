## **PREMIER PROMPT AMÉLIORÉ – Cahier des charges & Plan de développement**

### **1. Contexte et objectif global**

Développer une application web fullstack pour la **gestion de projet et le suivi des incidents** dans une résidence en copropriété.  
L’outil doit permettre :  

- Un **suivi chronologique** des incidents, actions et interventions.  
- Une **traçabilité complète** des échanges, décisions et pièces jointes.  
- Une **supervision des prestataires** sous l’autorité d’un syndic et d’un comité de syndic (CS).

---

### **2. Acteurs et périmètre fonctionnel**

**Prestataires concernés (4)** :

| Société | Domaine                   |
| ------- | ------------------------- |
| DMR     | Jardinage & espaces verts |
| DAMN    | Sécurité                  |
| MPRO    | Propreté                  |
| MBleu   | Piscines                  |

**Pour chaque prestataire, on doit gérer** :

- Objectifs contractuels et A.G. (Assemblée Générale)  
- Planning prévisionnel  
- Ressources humaines et matérielles affectées  
- Rapports d’activité (CS + gestionnaire local)

**Utilisateurs internes** :

- Syndic (gestionnaire principal)  
- Gestionnaire local (sur site)  
- Comité de syndic (membres du CS)  
- (Optionnel) Prestataires en accès limité pour déposer leurs comptes rendus

---

### **3. Fonctionnalités attendues (périmètre MVP)**

| Module                      | Fonctionnalités                                              |
| --------------------------- | ------------------------------------------------------------ |
| **Projets**                 | Créer, lire, mettre à jour, supprimer (CRUD) des projets liés à un prestataire ou à un objectif annuel |
| **Incidents**               | Ouvrir un ticket d’incident (avec priorité, type, affectation, pièces jointes) |
| **Actions**                 | Associer des lignes d’action à un incident ou à un projet, avec statut, échéance, responsable |
| **Suivi chronologique**     | Fil d’actualité / historique des commentaires, changements de statut, fichiers uploadés |
| **Upload de fichiers**      | Pièces jointes (PDF, images, Excel) sur les tickets et les actions |
| **Rapports & compte rendu** | Génération de synthèses par prestataire, par période, ou par type d’incident |
| **Tableau de bord**         | Vue d’ensemble des incidents ouverts, actions en retard, projet en cours |

---

### **4. Stack technique proposée (à valider)**

- **Backend** : Django + Django REST Framework (DRF)  
- **Tâches asynchrones** : Celery (pour envois d’emails, génération de rapports lourds)  
- **Base de données** : PostgreSQL (recommandée)  
- **Frontend** : Vue.js (composition API) + Bootstrap pour l’UI responsive  
- **Authentification** : JWT (via DRF) ou Django session + permissions basées sur les rôles

---

### **5. Contraintes non-fonctionnelles**

- **Traçabilité** : chaque modification doit être loguée (utilisateur, date, ancienne/valeur)  
- **Sécurité** : séparation stricte entre les données des prestataires (si accès externe)  
- **Performance** : temps de réponse < 2s pour les écrans de listing  
- **Extensibilité** : possibilité d’ajouter d’autres prestataires à l’avenir

---

### **6. Contradictions identifiées dans le prompt initial**

| Contradiction / Zone floue                                   | Résolution proposée                                          |
| ------------------------------------------------------------ | ------------------------------------------------------------ |
| "Gestion de projet" vs "suivi des incidents"                 | Les **projets** sont des containers globaux (ex : contrat annuel DMR). Les **incidents** sont des événements ponctuels rattachés à un projet ou à un prestataire. Les **actions** sont des tâches correctives ou préventives. |
| "Objectifs définis par contrat" vs "suivi par rapport aux objectifs" | Intégrer des **indicateurs (KPIs)** dans les projets (ex : % de surface tondue, nombre d’interventions sécurité), avec possibilité de saisir des relevés périodiques (via des rapports). |
| "Compte rendu du CS" et "gestionnaire local"                 | Deux rôles distincts : le gestionnaire local saisit les constats quotidiens, le CS valide ou demande des ajustements. Prévoir des **workflows de validation** si nécessaire. |
| "Suivi chronologique" vs "upload de pièces jointes"          | Lier les fichiers à des **événements** (création d’incident, action, commentaire) pour conserver le fil temporel. |
| "4 prestataires fixes" vs "évolutivité"                      | Dès le départ, modéliser une table `Prestataire` générique, avec un champ `type` ou `specialite`. Cela permet d’ajouter un 5e sans refonte. |

---

### **7. Plan de développement proposé (phases)**

**Phase 1 – Cadrage & conception (1 semaine)**  

- Rédaction du cahier des charges détaillé (ce document)  
- Modélisation UML / MPD (schéma de base de données)  
- Wireframes (maquettes fonctionnelles) pour validation avec le syndic

**Phase 2 – Backend (Django + DRF) (2 semaines)**  

- Modèles : Projet, Incident, Action, Prestataire, Utilisateur, Fichier, Commentaire, Log  
- API REST : endpoints CRUD + authentification JWT  
- Gestion des permissions (rôles : syndic, gestionnaire, CS, prestataire)  
- Celery pour envoi de notifications et génération de PDF

**Phase 3 – Frontend (Vue.js) (2 semaines)**  

- Layout avec Bootstrap, composants réutilisables (tableaux, formulaires, modals)  
- Dashboard : statistiques (incidents ouverts, actions en retard)  
- Vues : liste projets, détails projet avec onglets (incidents, actions), timeline  
- Upload de fichiers avec prévisualisation

**Phase 4 – Tests & Recette (1 semaine)**  

- Tests unitaires (backend) + tests end-to-end (Cypress ou Playwright)  
- Recette avec utilisateurs pilotes (syndic, gestionnaire local)  
- Corrections et ajustements

**Phase 5 – Déploiement & documentation (1 semaine)**  

- Dockerisation (si nécessaire)  
- Documentation technique et utilisateur  
- Mise en production (serveur dédié ou cloud)

---

### **8. Livrables attendus**

- Code source (backend + frontend) dans un repository (Git)  
- Scripts de migration de base de données  
- Fichier `README.md` avec procédure d’installation  
- Documentation utilisateur (guide de prise en main)  
- Plan de tests

---

### **9. Questions ouvertes à trancher avec le commanditaire**

- Les prestataires auront-ils un accès en lecture/écriture à leurs propres données ?  
- Faut-il un module de reporting avancé (export Excel, graphiques) ?  
- Quel niveau de granularité pour les logs d’audit ?  
- L’application doit-elle gérer plusieurs résidences (multi-sites) ? *(pour anticiper)*

---

### **10. Proposition de planning global**

| Étape           | Durée estimée                                        |
| --------------- | ---------------------------------------------------- |
| Conception      | 1 semaine                                            |
| Backend         | 2 semaines                                           |
| Frontend        | 2 semaines                                           |
| Tests & Recette | 1 semaine                                            |
| Déploiement     | 1 semaine                                            |
| **Total**       | **7 semaines** (avec une marge de 15% = ~8 semaines) |

---

**Si cette structuration vous convient, nous pouvons passer à la rédaction des spécifications techniques (API, modèles, maquettes).**

-----

Voici le **prompt final mis à jour** pour Claude Code, intégrant toutes tes décisions.