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

1. Rechercher une ligne, une direction, une date et un trajet ouvert. Le filtre par date reste disponible; la catégorie du véhicule peut aussi être filtrée parmi ECO, ECO+ et PRESTIGE.
2. Choisir le nombre de places et confirmer la réservation.
3. La plateforme vérifie la disponibilité, l’horaire, le tarif et l’absence
   d’une autre réservation active. Les places sont attribuées dans l’ordre
   d’arrivée et le trajet garde une copie de l’itinéraire réservé.
4. Le passager et le conducteur confirment chacun la prise en charge. Le
   conducteur peut démarrer le trajet lorsque ces deux confirmations sont
   enregistrées.
5. Confirmer le paiement séparément depuis son espace. Le paiement est marqué
   confirmé quand les deux parties l’ont confirmé; il ne bloque pas la fin
   du trajet.
6. Signaler un incident associé à la réservation. Après la fin du trajet,
   évaluer le conducteur et le véhicule.

Un passager ne peut conserver qu’une réservation active à la fois. Les pages
des espaces ne modifient pas les trajets lors d’une requête GET. La commande
`python manage.py cloturer_trajets` clôture les trajets échus et leurs
réservations. Aucun planificateur périodique n’est configuré dans le dépôt;
il faut en configurer un dans l’environnement d’hébergement pour automatiser
la clôture.

### Conducteur

1. Enregistrer un véhicule dans **Mes véhicules**.
2. Déclarer une disponibilité avec son véhicule, une ligne, une variante et
   un créneau. Le départ doit être entre 08:00 et 18:00 et au moins 90 minutes
   après la déclaration.
3. La disponibilité valide crée et publie automatiquement le trajet. Le
   tarif et la durée sont ceux configurés par l’administrateur; le conducteur
   ne peut utiliser que ses propres véhicules.
4. Suivre les réservations reçues, confirmer la prise en charge, puis démarrer
   le trajet après confirmation des deux parties. Le paiement reste une
   confirmation distincte.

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

Avant d’activer une variante, configurer son sens, ses étapes dans l’ordre,
sa durée et son tarif. Un retour nécessite sa propre variante et ses étapes;
l’application ne retourne pas automatiquement l’ordre d’un trajet aller.
Les valeurs de prix et de durée doivent être fournies par l’administration,
pas déduites ou inventées. Les critères de confort du véhicule sont évalués
à son ajout et déterminent automatiquement sa catégorie parmi ECO, ECO+ et
PRESTIGE.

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

Le point `GET /health/` vérifie la connexion à la base et la présence des
colonnes du modèle de trajet. Il renvoie `{"status": "ok"}` si ces contrôles
réussissent, sinon HTTP 503 avec `{"status": "unavailable"}`. Il ne valide pas
les données propres à chaque espace. Les erreurs des vues et du contrôle de
santé sont consignées dans les journaux du service pour faciliter leur
diagnostic.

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
répétable: elle crée les lignes, variantes et étapes de départ manquantes,
sans écraser les modifications de l’administration.

### Créer le compte administrateur local

Définir `DJANGO_ADMIN_USERNAME`, `DJANGO_ADMIN_PASSWORD` et, facultativement,
`DJANGO_ADMIN_EMAIL` dans l’environnement, puis lancer:

```powershell
python manage.py ensure_admin
```

Pour créer un nouveau compte, le mot de passe doit compter au moins 14
caractères. La commande ne remplace jamais le mot de passe d’un compte
existant et ne réactive pas un compte existant. Ne placez pas de vrais mots
de passe dans le dépôt ou dans ce guide.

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

La configuration actuelle a `autoDeploy: true`: un push GitHub sur la branche
connectée peut déclencher un déploiement. Surveiller les journaux de
construction et de démarrage dans Render, puis tester la page publique et les
fonctions authentifiées.

La commande `python manage.py cloturer_trajets` doit être planifiée
périodiquement pour mettre à jour les trajets échus. Le dépôt ne crée pas de
service Cron Render; sa configuration et son coût doivent être décidés avant
de l’ajouter. Les secrets de la base et de Django doivent être configurés
séparément et ne doivent jamais être copiés dans les fichiers du dépôt.

La commande `reset_database` est destructive et n’est pas une étape normale
du déploiement. Ne l’exécuter que pour une réinitialisation explicitement
demandée et après avoir vérifié les sauvegardes et la base ciblée.
