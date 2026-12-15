# Yaoundé Covoiturage

Application Django de covoiturage pour les lignes périurbaines de Yaoundé. Django ORM utilise SQLite par défaut en local et PostgreSQL lorsque `DATABASE_URL` est défini. En production, `DATABASE_URL` est obligatoire.

## Lancer l'application sur Windows

```powershell
.\venv\Scripts\Activate.ps1
$env:DJANGO_ENV = "development"
$env:DJANGO_DEBUG = "True"
python manage.py migrate
python manage.py runserver
```

Le site est servi sur `http://127.0.0.1:8000/`. Pour créer un compte d'administration Django, exécuter `python manage.py createsuperuser`. L'administration métier est accessible dans le site, sous `/gestion-admin/`.

Pour créer le compte administrateur local `TBK`, renseigner `DJANGO_ADMIN_PASSWORD` dans `.env` avec un mot de passe unique d'au moins 14 caractères, puis exécuter `python manage.py ensure_admin`. Le même compte permet de se connecter au site et à l'administration Django (`/admin/`); Django stocke un hash du mot de passe, pas sa valeur en clair. Ne mettez jamais le mot de passe dans le dépôt, `.env.example` ou `render.yaml`.

Pour un redéploiement avec compte administrateur, définir dans Render les variables `DJANGO_ADMIN_USERNAME`, `DJANGO_ADMIN_PASSWORD` et `DJANGO_ADMIN_EMAIL`, puis utiliser `ensure_admin` au build. Ces variables ne sont jamais écrites dans le dépôt. Si un mot de passe temporaire est utilisé, il doit être changé depuis `/admin/password_change/` après la première connexion.

Copier `.env.example` vers `.env` pour conserver les valeurs locales à renseigner. Django charge automatiquement ce fichier ignoré par Git. Ne jamais enregistrer le vrai mot de passe ou la clé secrète dans `.env.example`, dans le dépôt ou dans `render.yaml`. Pour PostgreSQL local, définir `DATABASE_URL`; sans cette variable, le projet continue d'utiliser SQLite.

## Vérifications

```powershell
python manage.py check
python manage.py makemigrations --check
python manage.py test
```

La commande `python manage.py cloturer_trajets` expire également les demandes de trajets dépassées. Pour l'exécuter périodiquement, la planifier dans le Planificateur de tâches Windows ou cron.

## Déploiement

La configuration Render est préparée dans `render.yaml` et `build.sh`. Suivre [le guide PostgreSQL, Neon et Render](docs/CONFIGURATION_POSTGRESQL.md). Aucun service ni compte n'a été créé et aucun secret n'est stocké dans le dépôt. Render Free ne fournit pas de tâche cron gratuite; le nettoyage périodique doit être lancé manuellement, planifié sur une machine disponible, ou exécuté par un service de tâches payant.

## Parcours et règles métier

- Les huit lignes directionnelles couvrent Leboudi, Nomayos, Soa et Mbankomo. Le passager choisit une ligne avant de consulter ses variantes et leurs étapes ordonnées. Les parcours hérités sans source ont été conservés mais désactivés lorsqu'ils n'étaient pas étayés; consulter le [rapport des itinéraires initiaux](docs/ITINERAIRES_INITIAUX.md).
- L'ordre et les distances d'étape appartiennent à chaque variante; les réservations conservent un instantané de leur itinéraire afin que les modifications administratives ne changent pas leur historique.
- Les horaires hebdomadaires, les durées, les tarifs et les intervalles sont administrables. Une déclaration de trajet respecte le délai minimal configuré de 90 minutes.
- Valeurs indicatives préremplies : 120 minutes pour Leboudi, 90 minutes pour les autres lignes, 15 minutes d'embarquement et, par passager, 1 000 FCFA (ECO), 1 500 FCFA (CONFORT), 2 000 FCFA (CONFORT PLUS) ou 2 500 FCFA (PRESTIGE). Les tarifs sont modifiables par l'administration, mais les seuils ECO 4–6, CONFORT 7–10, CONFORT PLUS 11–13 et PRESTIGE 14–16 sont fixes.
- Un passager peut réserver un trajet publié ou demander une place pour une ligne et une date, avec une tranche horaire facultative. Sans préférence, l'attribution suit les départs du plus tôt au plus tard; les passagers restent servis FIFO et l'annulation libère la place pour la demande suivante.
- L'administration suit les disponibilités et demandes en attente dans « Files de véhicules »; la page se rafraîchit toutes les 15 secondes.
- La capacité maximale d'un véhicule est strictement limitée à cinq passagers.
- Les nouvelles lignes reçoivent automatiquement leurs horaires et tarifs de base; les tarifs personnalisés existants ne sont pas remplacés.
- La limitation des tentatives de connexion utilise le cache Django. Le cache mémoire local convient au développement sur un seul processus; une installation multi-processus doit configurer un backend de cache partagé.

## Documents du projet

- [Schéma relationnel](docs/SCHEMA_RELATIONNEL_YAOUNDE_COVOITURAGE.pdf)
- [Architecture technique](docs/ARCHITECTURE_TECHNIQUE.pdf)
- [Cahier des charges](docs/CAHIER_DES_CHARGES_YAOUNDE_COVOITURAGE.pdf)
- [Configuration PostgreSQL ultérieure](docs/CONFIGURATION_POSTGRESQL.md)
- [Correspondance UML et architecture](docs/PRESENTATION_TECHNIQUE.md)
- [Itinéraires initiaux, sources et limites de vérification](docs/ITINERAIRES_INITIAUX.md)

Les dépendances Python déclarées sont dans `requirements.txt`; `.python-version` sélectionne Python 3.14.10 pour Render. Les photos de profil et de véhicule ne sont pas téléversables en production tant qu'un stockage média externe persistant n'est pas configuré; les fichiers médias ne doivent pas être conservés sur le disque éphémère Render.

La base PostgreSQL locale ou Neon doit être créée séparément; le transfert des données SQLite et la connexion de GitHub/Render restent des opérations manuelles décrites dans le guide.
