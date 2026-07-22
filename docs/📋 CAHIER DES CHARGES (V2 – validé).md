## 📋 CAHIER DES CHARGES (V2 – validé)

### 1. Concept des "Projets"

- **Projet** = **Contrat annuel** (ex: DMR 2026) **OU** **Objectif ponctuel** (ex: Création jardin fruitier).
- **Incident** = Peut être **indépendant** (sans lien projet) ou rattaché à un projet.

### 2. Objectifs & Suivi (métier)

- **Tâches régulières** : fréquence définie (ex: Tonte X semaines, Arrosage, Désherbage).
- **Travaux ponctuels** : devis, presta externe, suivi projet (ex: terrassement, système goutte-à-goutte).
- **Saisie des relevés** : uniquement le **Gestionnaire local**.

### 3. Règles de gestion (Permissions)

| Acteur                      | Voir autres prestas  | Modifier incident (créé par gest.) | Créer incident        | Valider action terminée |
| :-------------------------- | :------------------- | :--------------------------------- | :-------------------- | :---------------------- |
| **Prestataire** (DMR, etc.) | **NON** (cloisonné)  | **NON**                            | OUI (sur ses tickets) | NON                     |
| **Gestionnaire local**      | OUI (via export PDF) | OUI                                | OUI                   | OUI                     |
| **CS** (Comité)             | OUI (lecture)        | NON                                | **OUI**               | **OUI**                 |
| **Syndic**                  | OUI                  | OUI                                | OUI                   | OUI                     |

> *Remarque* : Le gestionnaire peut **exporter un PDF** des incidents pour communication externe.

### 4. Pièces jointes (upload)

- Attachable aux **3 niveaux** : Projet / Incident / Action.
- **Taille max** : *à préciser* (propose 20 Mo par défaut).

---

## 🔧 PLAN SPEC POUR CLAUDE CODE (Dev)

### Architecture Technique (inchangée)

- **Back** : Django + DRF + Celery (pour PDF/emails).
- **Front** : Vue.js (Composition API) + Bootstrap.
- **DB** : PostgreSQL.

### Modèles de données (prioritaires)

```python
# 1. Projet
- type: str (choices: ['annuel', 'ponctuel'])
- prestataire: FK (Prestataire) # null si incident indépendant possible
- objectif_description: text
- date_debut, date_fin

# 2. Incident (Ticket)
- titre, description, priorité, statut
- projet: FK (null=True, blank=True) # INDEPENDANT possible
- createur: FK (User) # Peut être CS ou gestionnaire

# 3. Action (ligne d'action)
- incident: FK (nullable) / projet: FK (nullable)
- responsable, échéance, statut
- validation_CS: bool (pour le Q4)

# 4. Relevé/Objectif (spécifique métier)
- projet: FK
- type: ['regulier', 'ponctuel']
- frequence (si régulier): str (ex: "2 semaines")
- date_realisation, commentaire (saisi par gestionnaire)

# 5. PieceJointe (générique)
- content_type (Project, Incident, Action)
- object_id, fichier, date_upload
```

### Permissions DRF (à implémenter)

- `IsPrestatairePropre` : filtre queryset sur `prestataire = user.prestataire`.
- `IsGestionnaireOrSyndic` : CRUD complet.
- `IsCS` : `POST` incident, `PATCH` action (validation seulement).

### Endpoints API (MVP)

| Endpoint           | Méthode             | Permission            |
| :----------------- | :------------------ | :-------------------- |
| `/api/projets/`    | GET/POST            | Gest/Syndic           |
| `/api/incidents/`  | GET (filtré) / POST | CS, Gest, Presta      |
| `/api/actions/`    | PATCH (validation)  | CS, Gest              |
| `/api/export-pdf/` | POST                | Gest (genère PDF)     |
| `/api/upload/`     | POST (générique)    | Tous (lié à ID objet) |

### Tâches Celery

- `generate_incident_report_pdf(user_id, incident_ids)`.

### Frontend (Vue) – Pages clés

1. **Dashboard** : Stats ( (incidents ouincidents ouverts/actions retardverts/actions retard).
2. **List).
3. **Liste Projets** : Fe Projets** : Filtre pariltre par type (ann type (annuel/ponuel/ponctuelctuel).
4. **D).
5. **Détail Projetétail Projet** : Ong** : Onglets "lets "Incidents" +Incidents" + "Actions" + "Actions" + "Relev "Relevés".
6. **Upload** :és".
7. **Upload** : Dans Dans le dé le détail,tail, bout bouton "Ajon "Ajouterouter pièce jointe" pièce jointe" avec sé avec sélection dulection du niveau.

---

###  Contraintes non-fonctionnelles

- **Traçabilité** : chaque modification doit être loguée (utilisateur, date, ancienne/valeur)  
- **Sécurité** : séparation stricte entre les données des prestataires (si accès externe)  
- **Performance** : temps de réponse < 2s pour les écrans de listing  
- **Extensibilité** : possibilité d’ajouter d’autres prestataires à l’avenir