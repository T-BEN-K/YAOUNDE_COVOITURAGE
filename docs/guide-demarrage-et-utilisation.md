# Yaoundé Covoiturage

## Guide d’utilisation et d’exécution

Application Django de covoiturage pour les lignes périurbaines de Yaoundé.
Ce guide présente les parcours des utilisateurs, les règles principales et
les étapes pour lancer, vérifier et déployer l’application.

## 1. Parcours des utilisateurs

### Accueil, inscription et profil

L’accueil public propose uniquement **Se connecter** et **Créer un compte**.
Un nouvel utilisateur choisit le rôle **Passager** ou **Conducteur** pendant
l’inscription; le rôle administrateur est réservé à la configuration de
l’administration. Après connexion, chaque rôle est envoyé vers son espace.
La page **Profil** sert à modifier les informations personnelles.

### Passager

1. Rechercher une ligne, une direction et un trajet ouvert.
2. Choisir le nombre de places et confirmer la réservation.
3. La plateforme vérifie la disponibilité, l’horaire, le tarif et l’absence
   d’une autre réservation active. Les places sont attribuées dans l’ordre
   d’arrivée et le trajet garde une copie de l’itinéraire réservé.
4. Confirmer la prise en charge et le paiement depuis l’espace passager.
   Le conducteur confirme également ces éléments; le paiement est marqué
   confirmé quand les deux parties l’ont confirmé.
5. Signaler un incident associé à la réservation. Après la fin du trajet,
   évaluer le conducteur et le véhicule.

Un passager ne peut conserver qu’une réservation active à la fois. Les pages
des espaces ne modifient pas les trajets lors d’une requête GET. La commande
`python manage.py cloturer_trajets` clôture les trajets échus et leurs
réservations; pour une clôture automatique, configurer cette commande dans un
planificateur périodique de l’environnement d’hébergement.

### Conducteur

1. Enregistrer un véhicule dans **Mes véhicules**.
2. Déclarer une disponibilité avec son véhicule, une ligne et un horaire.
3. Publier le trajet à partir d’une disponibilité. Un conducteur ne peut
   utiliser que ses propres véhicules.
4. Suivre les réservations reçues et confirmer la prise en charge et le
   paiement.

L’espace conducteur indique les disponibilités futures, les véhicules, les
trajets publiés et les réservations. Sans véhicule, il guide vers l’ajout d’un
véhicule; sans disponibilité, il explique qu’il faut en déclarer une avant de
publier.

### Administrateur

L’espace d’administration intégré permet de gérer les comptes, les incidents,
les lignes, les variantes, les étapes de parcours et les véhicules. Pour les
autres comptes, l’administrateur peut modifier le profil et le rôle, ou
suspendre/réactiver l’accès. Un compte suspendu ne peut plus se connecter.
L’administrateur ne peut ni modifier ni suspendre son propre compte depuis
cette interface: ses informations se gèrent uniquement dans **Profil**.
Le changement de rôle est refusé lorsque des véhicules, disponibilités,
trajets, réservations ou incidents sont déjà associés au compte.

## 2. Comment l’application s’exécute

1. Le navigateur envoie une requête HTTP à Django.
2. `config/urls.py` dirige la requête vers le module concerné: `utilisateurs`,
   `vehicules`, `trajets`, `reservations` ou `gestion`.
3. Les vues vérifient la connexion, le rôle et les permissions; les formulaires
   valident les données. Les services métier réalisent les opérations qui
   doivent respecter les règles de réservation, de confirmation et de clôture.
4. Les modèles Django et l’ORM lisent et enregistrent les comptes, parcours,
   véhicules, trajets, réservations, paiements, incidents et évaluations.
5. Django rend les pages HTML depuis `templates/`. Les feuilles CSS et images
   locales de `static/` assurent la présentation; en production, WhiteNoise
   sert les fichiers statiques collectés.
6. Le serveur WSGI `config.wsgi:application` est servi en production par
   Gunicorn. L’application utilise SQLite par défaut en développement et
   PostgreSQL si `DATABASE_URL` est défini.

Le point `GET /health/` vérifie la connexion à la base avec une requête simple.
Il renvoie `{"status": "ok"}` si elle répond, sinon HTTP 503 avec
`{"status": "unavailable"}`. Il ne valide pas les données propres à chaque
espace. Les erreurs des vues et du contrôle de santé sont consignées dans les
journaux du service pour faciliter leur diagnostic.

## 3. Lancer en local sous Windows

Depuis la racine du dépôt, avec Python installé:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_base
python manage.py runserver
```

Ouvrir ensuite `http://127.0.0.1:8000/`. Sans `DATABASE_URL`, les données
locales sont enregistrées dans `db.sqlite3`. La commande `seed_base` est
répétable: elle initialise ou met à jour les quatre lignes et douze variantes
de départ.

### Créer le compte administrateur local

Définir `DJANGO_ADMIN_USERNAME`, `DJANGO_ADMIN_PASSWORD` et, facultativement,
`DJANGO_ADMIN_EMAIL` dans l’environnement, puis lancer:

```powershell
python manage.py ensure_admin
```

Pour créer un nouveau compte, le mot de passe doit compter au moins 14
caractères. La commande ne remplace jamais le mot de passe d’un compte
existant. Elle n’élève un compte existant au rôle administrateur que si le
mot de passe fourni correspond déjà à son mot de passe enregistré. Ne placez
pas de vrais mots de passe dans le dépôt ou dans ce guide.

## 4. Vérifications avant livraison

```powershell
python manage.py check
python manage.py makemigrations --check
python manage.py test
```

La première commande vérifie la configuration Django, la deuxième détecte des
migrations de modèle manquantes et la dernière exécute les tests automatisés.

## 5. Déploiement Render

Le dépôt décrit un service web Python dans `render.yaml`. Configurer dans
Render les variables suivantes, sans les enregistrer dans Git:

- `DJANGO_ENV=production` et `DJANGO_DEBUG=False`;
- `DJANGO_SECRET_KEY`, générée et conservée comme secret;
- `DJANGO_ALLOWED_HOSTS`, avec le nom d’hôte public;
- `DATABASE_URL`, fourni par la base PostgreSQL;
- `DJANGO_ADMIN_USERNAME`, `DJANGO_ADMIN_PASSWORD` et éventuellement
  `DJANGO_ADMIN_EMAIL`;
- `PORT`, fourni automatiquement par Render.

Le script `build.sh` installe les dépendances, collecte les fichiers statiques,
applique les migrations, vérifie le compte administrateur et initialise les
données de parcours. Au démarrage, `start.sh` applique les migrations puis
lance Gunicorn sur `0.0.0.0:$PORT`. Le contrôle de santé Render est
`/health/`.

La configuration actuelle a `autoDeploy: false`: un push GitHub ne déclenche
pas à lui seul un déploiement. Après avoir poussé les changements, lancer le
déploiement depuis le tableau de bord Render. Surveiller les journaux de
construction et de démarrage, puis tester la page publique et les fonctions
authentifiées.

La commande `reset_database` est destructive et n’est pas une étape normale
du déploiement. Ne l’exécuter que pour une réinitialisation explicitement
demandée et après avoir vérifié les sauvegardes et la base ciblée.
