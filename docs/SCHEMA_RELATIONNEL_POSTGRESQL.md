# Schéma relationnel PostgreSQL — Yaoundé Covoiturage

Ce document décrit la structure réellement créée par les migrations Django. Le moteur vérifié localement est PostgreSQL. Les noms affichés sont les noms physiques des tables.

## Base locale vérifiée

- Base: `yaounde_covoiturage`
- Rôle de connexion: `yaounde_app`
- Vérification: Django rapporte `VENDOR=postgresql`
- Outil de mapping recommandé: **DBeaver Community**, absent du sujet comme exigence nommée. Le sujet ne cite aucun outil de modélisation graphique particulier.
- Outil ORM réel: **Django ORM**, avec `dj-database-url` et `psycopg`.

## Tables métier

| Table | Rôle |
|---|---|
| `utilisateurs_utilisateur` | Comptes, rôles passager/conducteur/administrateur |
| `utilisateurs_conducteur` | Profil conducteur 1-1 |
| `utilisateurs_passager` | Profil passager 1-1 |
| `vehicules_categorie` | Catégories ECO, CONFORT, CONFORT PLUS, PRESTIGE |
| `vehicules_criterecategorie` | Données historiques de critères; le classement est désormais fixe |
| `vehicules_vehicule` | Véhicules, capacité maximale cinq passagers |
| `vehicules_evaluationvehicule` | Évaluation détaillée du véhicule |
| `trajets_ligne` | Lignes directionnelles |
| `trajets_etape` | Étapes appartenant à une ligne |
| `trajets_variante` | Variantes d'itinéraire |
| `trajets_varianteetape` | Liaison N-N ordonnée variante/étape |
| `trajets_reglehoraire` | Horaires, créneaux et fenêtres de réservation |
| `trajets_tarif` | Tarif par ligne et catégorie |
| `trajets_disponibilite` | Déclaration de disponibilité d'un conducteur |
| `trajets_trajet` | Trajet publié et ses places |
| `reservations_reservation` | Réservation attribuée à un passager |
| `reservations_demandetrajet` | Demande ou file d'attente |
| `paiements_paiement` | Paiement en personne à confirmations doubles |
| `incidents_incident` | Incident lié à une réservation ou un trajet |
| `evaluations_avis` | Note conducteur/passager |
| `gestion_parametresysteme` | Paramètres métier configurables |
| `annonces_annonce` | Annonces publiques |

Les tables Django techniques `django_migrations`, `django_content_type`, `auth_permission`, `auth_group`, `auth_group_permissions`, `utilisateurs_utilisateur_groups`, `utilisateurs_utilisateur_user_permissions`, `django_admin_log` et `django_session` servent aux migrations, permissions, sessions et journal d'administration.

## Clés primaires

Toutes les tables métiers utilisent une clé primaire `id` de type `BIGINT` générée par Django, sauf les tables de liaison héritées ou techniques où Django utilise les champs de clé définis par le framework. `django_migrations` utilise son propre `id`.

## Relations principales

- `Utilisateur` 1-1 `Conducteur`
- `Utilisateur` 1-1 `Passager`
- `Utilisateur` 1-N `Vehicule`
- `Categorie` 1-N `Vehicule`
- `Categorie` 1-N `CritereCategorie`
- `Ligne` 1-N `Etape`
- `Ligne` 1-N `Variante`
- `Variante` N-N `Etape` via `VarianteEtape`
- `Ligne` 1-N `RegleHoraire`
- `Ligne` 1-N `Tarif` 1-N `Categorie`
- `Conducteur` 1-N `Disponibilite`
- `Conducteur` 1-N `Trajet`
- `Vehicule` 1-N `Trajet`
- `Ligne` 1-N `Trajet`
- `Variante` 1-N `Trajet`
- `Trajet` 1-N `Reservation`
- `Utilisateur/Passager` 1-N `Reservation`
- `Reservation` 1-1 `Paiement`
- `Reservation` 1-1 `DemandeTrajet`
- `Reservation` 1-1 `Avis`
- `Reservation` 1-1 `EvaluationVehicule`
- `Utilisateur/Passager` 1-N `DemandeTrajet`
- `Utilisateur/Conducteur` 1-N `Incident`

## Contraintes importantes

- Capacité véhicule: entier 1 à 5.
- Une seule réservation active par passager.
- Ordre d'arrivée unique dans chaque trajet.
- Une seule demande en attente par passager.
- Une variante ne peut lister deux fois la même étape ni utiliser deux fois le même ordre.
- Une ligne doit avoir une même étape dans le périmètre de ses variantes.
- Note conducteur/véhicule comprise entre 1 et 5.
- Immatriculation unique.
- Téléphone unique lorsqu'il est renseigné.
- CNI et permis conducteur uniques lorsqu'ils sont renseignés.
- Disponibilité unique par conducteur et heure.
- Une disponibilité n'est pas dupliquée pour une même ligne, date, règle et rang.

## Nombre d'enregistrements vérifié sur la base locale

| Table | Nombre |
|---|---:|
| `utilisateurs_utilisateur` | 3 |
| `utilisateurs_conducteur` | 1 |
| `utilisateurs_passager` | 1 |
| `vehicules_categorie` | 3 |
| `vehicules_criterecategorie` | 12 |
| `vehicules_vehicule` | 1 |
| `vehicules_evaluationvehicule` | 0 |
| `trajets_ligne` | 16 |
| `trajets_etape` | 113 |
| `trajets_variante` | 26 |
| `trajets_varianteetape` | 168 |
| `trajets_reglehoraire` | 280 |
| `trajets_tarif` | 24 |
| `trajets_disponibilite` | 0 |
| `trajets_trajet` | 0 |
| `reservations_reservation` | 0 |
| `reservations_demandetrajet` | 0 |
| `paiements_paiement` | 0 |
| `incidents_incident` | 0 |
| `evaluations_avis` | 0 |
| `gestion_parametresysteme` | 6 |
| `annonces_annonce` | 0 |
| `django_admin_log` | 0 |
| `auth_permission` | 108 |
| `auth_group` | 0 |
| `django_content_type` | 27 |
| `django_session` | 0 |

## Diagramme

```mermaid
erDiagram
  UTILISATEUR ||--o| CONDUCTEUR : profil
  UTILISATEUR ||--o| PASSAGER : profil
  UTILISATEUR ||--o{ VEHICULE : conduit
  CATEGORIE ||--o{ CRITERECATEGORIE : definit
  CATEGORIE ||--o{ VEHICULE : classe
  UTILISATEUR ||--o{ TRAJET : publie
  VEHICULE ||--o{ TRAJET : realise
  LIGNE ||--o{ ETAPE : contient
  LIGNE ||--o{ VARIANTE : propose
  VARIANTE }o--o{ ETAPE : "VarianteEtape"
  LIGNE ||--o{ REGLEHORAIRE : planifie
  LIGNE ||--o{ TARIF : facture
  CATEGORIE ||--o{ TARIF : tarif
  TRAJET ||--o{ RESERVATION : accueille
  UTILISATEUR ||--o{ RESERVATION : reserve
  RESERVATION ||--o| PAIEMENT : confirme
  RESERVATION ||--o| INCIDENT : genere
  RESERVATION ||--o| AVIS : note
  UTILISATEUR ||--o{ DEMANDETRAJET : demande
  LIGNE ||--o{ DEMANDETRAJET : concerne
```

## PostgreSQL sous Windows

```powershell
psql -U postgres -d postgres
CREATE DATABASE yaounde_covoiturage OWNER yaounde_app;
psql -U yaounde_app -d yaounde_covoiturage
\dt
\d utilis_ateur
\d reservations_reservation
SELECT table_name FROM information_schema.tables WHERE table_schema='public';
SELECT count(*) FROM utilisateurs_utilisateur;
```

Remplacer `utilis_ateur` dans l'exemple par le nom exact affiché par `\dt`.

## Visualiser avec DBeaver

1. Installer DBeaver Community.
2. Nouvelle connexion → PostgreSQL.
3. Renseigner hôte, port `5432`, base `yaounde_covoiturage` et utilisateur local.
4. Activer SSL pour Neon.
5. Développer le schéma `public`.
6. Clic droit sur les tables → **View Diagram** ou **ER Diagram** selon la version.
7. Organiser les tables puis exporter en PNG, SVG ou PDF.

Ce logiciel n'était pas nommé dans le sujet. Il est proposé comme outil compatible PostgreSQL pour l'export graphique; Django ORM reste l'outil de création et de migration des tables.
