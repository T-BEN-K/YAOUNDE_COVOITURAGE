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

La commande `python manage.py seed_base` crée:

- les quatre lignes Leboudi, Nomayos, Soa et Mbankomo vers le Poste central;
- les trois variantes de chaque ligne;
- les étapes dans leur ordre;

Les trois variantes de Leboudi utilisent les distances indiquées dans le sujet INF221.
Les parcours des autres lignes restent marqués « à vérifier sur le terrain » et ne sont pas présentés comme des données cartographiques certifiées.

## Direction aller/retour

Chaque `Trajet` possède un champ `sens` (`ALLER` ou `RETOUR`). Les variantes restent les parcours de référence; l’interface inverse l’ordre des étapes pour un trajet retour.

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
