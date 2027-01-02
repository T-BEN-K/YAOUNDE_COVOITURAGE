# Yaoundé Covoiturage

Application Django de covoiturage conçue pour être simple à lire, à expliquer et à maintenir.

## Modules

- `utilisateurs` : compte personnalisé, rôles, inscription, connexion et profils.
- `vehicules` : véhicules des conducteurs.
- `trajets` : quatre lignes, douze variantes, étapes, disponibilités et trajets.
- `reservations` : réservations, paiements, incidents et évaluations.
- `gestion` : tableaux de bord public, passager, conducteur et administrateur.
- `config` : paramètres globaux, routes principales et contrôle de santé.
- `templates` : interfaces publiques et privées.
- `static` : feuille de style responsive.

## Données de départ

La commande `python manage.py seed_base` crée les données de base manquantes:

- les quatre lignes Leboudi, Nomayos, Soa et Mbankomo vers le Poste central;
- les trois variantes de chaque ligne;
- les étapes dans leur ordre;

Les trois variantes de Leboudi utilisent les distances indiquées dans le sujet INF221.
Les parcours des autres lignes restent marqués « à vérifier sur le terrain » et ne sont pas présentés comme des données cartographiques certifiées. Les exécutions suivantes préservent les modifications faites par l’administrateur.

## Direction aller/retour

Chaque variante active définit son sens (`ALLER` ou `RETOUR`) et son propre ordre d’étapes. Un trajet retour doit utiliser une variante retour configurée; l’application n’inverse pas automatiquement les étapes.

## Configuration avant publication

- L’administrateur configure pour chaque variante le sens, les étapes ordonnées, la durée estimée et le tarif. L’application ne fournit pas de tarifs ou de durées inventés.
- Les quatre critères du véhicule sont renseignés lors de son ajout; sa catégorie est calculée automatiquement parmi **ECO**, **ECO+** et **PRESTIGE**.
- Le conducteur déclare une disponibilité sur un créneau admissible. La déclaration crée et publie le trajet correspondant; il n’est pas nécessaire de le publier une seconde fois.
- Le départ doit être entre 08:00 et 18:00 et respecter un délai minimal de 90 minutes.
- Le passager peut filtrer les trajets par date; ce choix reste disponible dans la recherche.

Le conducteur ne peut démarrer le trajet qu’après les deux confirmations de prise en charge. La confirmation du paiement est distincte et ne bloque pas la clôture du trajet. La commande `python manage.py cloturer_trajets` traite les trajets échus; elle doit être exécutée périodiquement pour automatiser cette clôture. Aucun planificateur Render n’est configuré dans le dépôt.

## Règles importantes

- Un passager ne peut avoir qu’une réservation active.
- Les places sont attribuées dans l’ordre d’arrivée.
- Un conducteur ne peut publier qu’avec son propre véhicule.
- L’administrateur peut modifier ou suspendre les autres comptes, mais gère son propre compte depuis Profil.
- Un rôle ne peut pas être modifié après la création de données métier liées au compte.
- Le paiement nécessite deux confirmations, mais ne bloque jamais la fin du trajet.
- Le compte administrateur est créé uniquement lorsqu'il n'existe pas; un mot de passe existant n'est jamais écrasé.

## Lancer localement

```powershell
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_base
python manage.py runserver
```

Le guide d’utilisation et d’exécution, avec les procédures locales et Render, est disponible dans
[docs/guide-demarrage-et-utilisation.pdf](docs/guide-demarrage-et-utilisation.pdf).

## Vérifier

```powershell
python manage.py check
python manage.py makemigrations --check
python manage.py test
```

## Réinitialiser une base PostgreSQL existante

La réinitialisation n’est jamais automatique. Elle doit être lancée explicitement
dans l’environnement PostgreSQL après la mise à jour du code:

```powershell
$env:DJANGO_RESET_DATABASE="YES"
python manage.py reset_database --confirm
Remove-Item Env:DJANGO_RESET_DATABASE
```

Cette commande supprime le schéma `public`, applique toutes les migrations,
recrée les quatre lignes et les douze variantes, puis vérifie le compte
administrateur à partir des variables `DJANGO_ADMIN_*`.
