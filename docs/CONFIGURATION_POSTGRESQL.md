# PostgreSQL, Neon et Render

## Architecture de déploiement

- Django ORM reste l'unique couche d'accès aux données.
- Sans `DATABASE_URL`, le développement Windows/Ubuntu utilise la base SQLite locale existante.
- Avec `DATABASE_URL`, Django utilise PostgreSQL via `psycopg` 3. En production, la variable est obligatoire et SSL est activé.
- Le transfert SQLite → PostgreSQL n'est pas automatique : `migrate` crée le schéma mais ne transfère aucune donnée.
- `.python-version` sélectionne Python 3.14.10, version proposée par Render au moment de la préparation. Le projet local a également été vérifié avec Python 3.15.0.

## Développement Windows avec PostgreSQL local

SQLite reste intact et peut être repris à tout moment en supprimant `DATABASE_URL` du terminal. Pour créer une base isolée (ne pas utiliser un nom de base déjà contenant des données), ouvrir `psql` avec un compte administrateur local :

```powershell
& "C:\Program Files\PostgreSQL\19\bin\psql.exe" -U postgres -d postgres
```

Dans `psql`, choisir un mot de passe local et créer un rôle dédié :

```sql
CREATE ROLE yaounde_app LOGIN PASSWORD 'REMPLACER_LOCALEMENT';
CREATE DATABASE yaounde_covoiturage OWNER yaounde_app;
ALTER ROLE yaounde_app SET timezone TO 'Africa/Douala';
```

Puis, dans PowerShell, activer PostgreSQL pour ce terminal seulement :

```powershell
$env:DJANGO_ENV = "development"
$env:DATABASE_URL = "postgresql://yaounde_app:MOT_DE_PASSE_URL_ENCODE@127.0.0.1:5432/yaounde_covoiturage"
python manage.py check
python manage.py migrate
python manage.py runserver
```

Les caractères spéciaux du mot de passe doivent être encodés pour une URL. Ne pas mettre le vrai mot de passe dans le dépôt, un fichier suivi par Git ou une conversation. Les tests sont à exécuter sur SQLite ou sur une base PostgreSQL de test séparée, jamais sur une base réelle contenant des données.

## Ubuntu

Installer la version Python du projet, créer/activer un environnement virtuel et installer les dépendances :

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

En local, SQLite est le choix par défaut. Pour Neon, récupérer la chaîne de connexion dans le tableau de bord Neon et la définir dans l'environnement du processus :

```bash
export DJANGO_ENV=development
export DATABASE_URL='postgresql://ROLE:MOT_DE_PASSE@HOTE_NEON/BASE?sslmode=require'
python manage.py check
python manage.py migrate
```

Aucun serveur PostgreSQL local n'est requis sur Ubuntu si Neon est utilisé.

## Transfert prudent de SQLite vers une nouvelle base PostgreSQL

1. Faire une sauvegarde cohérente de SQLite, sans déplacer ni écraser `db.sqlite3` :

   ```powershell
   python -c "import sqlite3; source=sqlite3.connect('db.sqlite3'); target=sqlite3.connect('db.sqlite3.backup-before-postgres'); source.backup(target); target.close(); source.close()"
   ```

2. Tant que `DATABASE_URL` n'est pas définie, exporter les données SQLite :

   ```powershell
   Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
   python manage.py dumpdata --natural-foreign --exclude contenttypes --exclude auth.permission --exclude sessions --output export-sqlite.json
   ```

3. Créer une base PostgreSQL **neuve et dédiée à l'import**, définir son `DATABASE_URL`, puis exécuter `python manage.py migrate`.
4. Vérifier deux fois que `DATABASE_URL` désigne cette base neuve et non SQLite, Neon de production, ou une base PostgreSQL contenant déjà des données.
5. Sur cette base neuve seulement, vider les données de référence insérées par les migrations, puis importer la sauvegarde :

   ```powershell
   python manage.py flush --noinput
   python manage.py loaddata export-sqlite.json
   python manage.py check
   python manage.py showmigrations
   ```

   `flush` est destructif : ne jamais l'exécuter sur SQLite ni sur une base PostgreSQL déjà utilisée. Il n'est utilisé ici que sur la destination neuve avant son premier chargement. Garder `db.sqlite3` et sa sauvegarde comme source intacte.

6. Comparer les volumes de comptes, véhicules, trajets, réservations, paiements et incidents entre la source SQLite et la destination. Tester les connexions et parcours sur une base d'essai avant d'annoncer le transfert terminé. Le code de transfert n'a pas été exécuté ici, faute d'identifiants PostgreSQL disponibles.

Ne pas lancer les tests Django contre la base Neon de production : le runner crée une base de test et peut échouer faute de privilège `CREATEDB`. Utiliser SQLite, une base locale de test, ou une branche/base temporaire séparée.

## Sauvegarde PostgreSQL

Pour une base PostgreSQL locale ou la connexion **directe** Neon (pas le pooler), `pg_dump` demande le mot de passe sans l'inscrire dans la ligne de commande :

```powershell
# Pour Neon seulement (le PostgreSQL local peut conserver son réglage SSL habituel).
$env:PGSSLMODE = "require"
pg_dump -W -h HOTE -U ROLE -d BASE --format=custom --no-owner --file sauvegarde.dump
pg_restore -W -h HOTE -U ROLE -d BASE_RESTAURATION --no-owner sauvegarde.dump
```

Sous Ubuntu, les commandes `pg_dump` / `pg_restore` sont identiques; pour Neon, faire `export PGSSLMODE=require` dans le terminal avant de les lancer. Restaurer dans une base de restauration vide, vérifier les données, puis seulement décider manuellement de la mise en service. Ne pas ajouter `--clean` à la commande de restauration. Garder aussi des sauvegardes/export Neon selon les contrôles du compte.

## Déploiement GitHub → Neon → Render

1. **GitHub** : créer un dépôt vide, puis initialiser et pousser le projet (remplacer l'URL par celle fournie par GitHub) :

   ```powershell
   git init
   git add .
   git status
   git commit -m "Prepare Yaounde Covoiturage deployment"
   git branch -M main
   git remote add origin https://github.com/OWNER/REPOSITORY.git
   git push -u origin main
   ```

   Vérifier dans `git status` que `.env`, `db.sqlite3`, ses sauvegardes, `venv/` et `media/` ne sont pas ajoutés. Le dépôt GitHub n'a pas été créé ni connecté depuis cet environnement.
2. **Neon** : créer manuellement un projet et une base. Copier la chaîne **pooled** depuis *Connect* pour l'application; conserver la chaîne directe pour les outils d'administration et `pg_dump`. Ne pas communiquer les identifiants.
3. **Render** : connecter le dépôt GitHub, créer le service avec `render.yaml` (Blueprint) ou suivre les mêmes paramètres dans le tableau de bord. Au premier déploiement, saisir `DATABASE_URL` Neon et `DJANGO_SECRET_KEY` dans les champs secrets Render. Le YAML ne contient ni mot de passe ni clé.
4. Vérifier les journaux de build, l'application des migrations et `https://<hôte-render>/health/`. Le health check teste aussi une requête à la base PostgreSQL.
5. Si le nom d'hôte Render diffère de `yaounde-covoiturage.onrender.com`, adapter `DJANGO_ALLOWED_HOSTS`; ajouter aussi l'origine HTTPS exacte d'un domaine personnalisé à `DJANGO_CSRF_TRUSTED_ORIGINS`.

Le build exécute `collectstatic` et `migrate`. Le service utilise Gunicorn et WhiteNoise pour les ressources statiques. HTTPS, redirection SSL, HSTS et cookies sécurisés sont activés en production.

Le contrôle `manage.py check --deploy` signale volontairement l'absence de `SECURE_HSTS_INCLUDE_SUBDOMAINS` et `SECURE_HSTS_PRELOAD`. Ne les activer qu'après vérification de tous les sous-domaines et de leur HTTPS; le préchargement HSTS n'est pas nécessaire pour l'hôte Render partagé.

## Médias, tâches périodiques et limites du gratuit

- Les photos de profil et de véhicule ne sont pas téléversables en production, y compris dans l'administration, car Render Free a un système de fichiers éphémère. Aucun stockage externe n'est configuré et les médias locaux ne sont pas transférés avec les données SQL. Pour réactiver les photos, choisir et configurer explicitement un stockage objet persistant compatible S3; ne pas se contenter de `MEDIA_ROOT` sur Render.
- `python manage.py cloturer_trajets` est exécutable manuellement et peut être planifié sur Windows Task Scheduler ou le cron d'une machine Ubuntu persistante. Render Cron Jobs ont un coût minimum; aucun job payant n'est déclaré dans ce dépôt.
- Render Free met le service en veille après 15 minutes sans trafic et perd tous les fichiers locaux lors d'un redémarrage/déploiement. Neon est la base persistante choisie; le service gratuit Render n'est adapté qu'à une démonstration/présentation, pas à un service de covoiturage public critique ou garanti disponible.
- L'envoi de courriels n'est pas configuré : le backend actuel écrit dans la console. Ne pas annoncer de notifications par courriel sans configurer un fournisseur.
