# Présentation technique

## Architecture par domaine

Le projet est organisé autour de cinq applications métier:

- `utilisateurs`: identité, authentification et profils `Conducteur` / `Passager`.
- `vehicules`: catégories, critères, véhicules, vérification et évaluations de véhicule.
- `trajets`: lignes, variantes, horaires, tarifs, disponibilités et trajets.
- `reservations`: réservations, paiements, incidents, avis, formulaires, vues et services de cycle de vie.
- `gestion`: annonces, paramètres système, tableaux de bord et vues d'administration.

Les anciennes URL `/paiements/`, `/incidents/`, `/evaluations/` et `/annonces/` restent disponibles. Leurs modules sont de petits adaptateurs de compatibilité qui délèguent aux vues des domaines `reservations` ou `gestion`; ils ne déclarent plus les modèles de ces domaines.

## Classes UML et correspondance Django

`Personne` est la classe abstraite commune. Elle porte les attributs UML `sexe` et `age`, ainsi que les attributs de compte Django. `Utilisateur` en hérite pour conserver le modèle d'authentification Django et le modèle utilisateur personnalisé déjà en place. `Conducteur` et `Passager` sont des profils `OneToOneField` vers `Utilisateur`, plutôt que de nouveaux types de comptes. Cette conception matérialise les rôles tout en préservant la table et les migrations utilisateur existantes; elle reste une traduction relationnelle de l'héritage UML, et non une sous-classe concrète pour chaque rôle.

`Voiture` est le nom UML de la classe Django persistante `Vehicule`; l'alias `Voiture` facilite le repérage pédagogique sans renommer le modèle ou sa table.

| Classe UML / métier | Modèle Django canonique | Table conservée |
| --- | --- | --- |
| Personne | `utilisateurs.models.Personne` (abstraite) | aucune |
| Conducteur | `utilisateurs.models.Conducteur` (profil 1-1) | `utilisateurs_conducteur` |
| Passager | `utilisateurs.models.Passager` (profil 1-1) | `utilisateurs_passager` |
| Voiture | `vehicules.models.Vehicule` (`Voiture` est un alias) | `vehicules_vehicule` |
| Ligne | `trajets.models.Ligne` | `trajets_ligne` |
| Étape | `trajets.models.Etape` | `trajets_etape` |
| Variante d'itinéraire | `trajets.models.Variante` | `trajets_variante` |
| Étape ordonnée d'une variante | `trajets.models.VarianteEtape` | `trajets_varianteetape` |
| Trajet | `trajets.models.Trajet` | `trajets_trajet` |
| Réservation | `reservations.models.Reservation` | `reservations_reservation` |
| DemandeTrajet (file d'attente) | `reservations.models.DemandeTrajet` | `reservations_demandetrajet` |
| Paiement | `reservations.models.Paiement` | `paiements_paiement` |
| Incident | `reservations.models.Incident` | `incidents_incident` |
| Avis | `reservations.models.Avis` | `evaluations_avis` |
| Annonce | `gestion.models.Annonce` | `annonces_annonce` |

Les migrations de regroupement conservent les tables historiques et leurs données. Elles créent les tables de domaine manquantes lors d'une installation neuve; elles ne suppriment ni ne recréent la base SQLite courante. Une migration additive complète les durées manquantes et crée les tarifs indicatifs uniquement lorsqu'ils sont absents.

Chaque sens possède sa propre ligne. `Variante` décrit un itinéraire complet; `VarianteEtape` relie une étape à une variante avec son ordre et ses distances propres. L'ordre historique porté par `Etape` est conservé pour compatibilité, mais les parcours utilisent l'ordre de `VarianteEtape`. Les réservations stockent un instantané JSON du parcours utilisé, y compris les réservations existantes remplies par migration.

Les variantes héritées sans source ont été conservées. Les options non documentées les plus spéculatives sont désactivées, et les retours obtenus par inversion automatique sont explicitement « à confirmer ». L'administration peut réviser l'ordre des arrêts, documenter les sources et gérer l'état actif. Le détail des huit lignes, des variantes et des sources est dans [le relevé des itinéraires initiaux](ITINERAIRES_INITIAUX.md). Aucune durée de parcours n'est affirmée faute de source fiable de temps de circulation; les durées des règles de service restent des paramètres opérationnels.

## Entités et relations principales

- Un utilisateur peut avoir un profil conducteur ou passager; chaque profil appartient à un seul utilisateur.
- Un conducteur possède ses véhicules et publie des trajets.
- Un trajet relie une ligne, une variante, un conducteur et un véhicule.
- Une ligne directionnelle possède des variantes; chaque variante relie ses étapes dans un ordre et conserve sa provenance ainsi que son statut de vérification.
- Une réservation relie un passager à un trajet; une contrainte empêche plusieurs réservations actives pour un même passager.
- Une réservation conserve aussi une copie immuable de l'itinéraire au moment de sa création.
- Une demande de trajet relie un passager à une ligne et une date; la tranche horaire est facultative. Sans préférence, les véhicules sont recherchés par heure de départ croissante, puis par ordre de déclaration, tout en attribuant les places FIFO aux passagers.
- Un paiement, un avis et une évaluation de véhicule sont chacun liés à une réservation unique. Le paiement n'est créé qu'après la confirmation du passager et du conducteur.
- Les incidents peuvent référencer la réservation et le trajet concernés.

Les noms de tables et relations Django existants sont conservés. SQLite demeure le défaut local; `DATABASE_URL` sélectionne PostgreSQL avec le même ORM. La production refuse de démarrer sans cette variable. La migration 0007 rend facultative la préférence de tranche sans supprimer les données existantes.

## Opérations métier

Les modèles décrivent les entités et leurs relations; les règles de processus se trouvent dans des modules `services`:

- `vehicules/services/categories.py`: calcul de catégorie d'un véhicule.
- `vehicules/services/verification.py`: transitions de statut des véhicules.
- `utilisateurs/services/profiles.py`: création et synchronisation des profils selon le rôle.
- `trajets/services/availability.py` et `publication.py`: validation des créneaux et publication d'un trajet.
- `reservations/services/booking.py`: attribution FIFO, fenêtre d'ouverture, capacité réelle du véhicule, places restantes et annotations de disponibilité pour les listes.
- `reservations/services/queue.py`: demandes de passagers par ligne/date avec préférence facultative, recherche par heure de départ puis ordre de déclaration, attribution FIFO, annulation et réattribution des places libérées.
- `reservations/services/lifecycle.py`: prise en charge, fin de réservation et clôture des échéances.
- `reservations/services/payments.py`: double confirmation des paiements.
- `reservations/services/incidents.py`: signalement et traitement d'incidents.
- `reservations/services/evaluations.py`: enregistrement des évaluations du conducteur et du véhicule, calcul des notes moyennes.

Les vues lisent les requêtes, valident les formulaires, appellent les services, puis choisissent une réponse ou une redirection. Les tests fonctionnels du domaine sont regroupés sous les applications qui possèdent maintenant les modèles concernés.

## Opérations ORM de base

Les formulaires et l'administration Django exposent les opérations de gestion. Les appels ORM équivalents peuvent être présentés directement avec la classe UML `Voiture`:

```python
from vehicules.models import Voiture

# Enregistrer une nouvelle voiture (conducteur et catégorie déjà existants).
voiture = Voiture(
    conducteur=conducteur,
    categorie=categorie,
    marque="Toyota",
    modele="Yaris",
    couleur="Blanche",
    immatriculation="LT-123-AA",
    capacite_max=4,
)
voiture.save()

# Lister les voitures d'un conducteur.
voitures = Voiture.objects.filter(conducteur=conducteur)

# Modifier puis enregistrer une voiture existante.
voiture.capacite_max = 5
voiture.save(update_fields=["capacite_max"])
```

## Séquence métier

1. Le conducteur inscrit un véhicule; le service choisit sa catégorie selon les critères actifs.
2. Il publie un trajet sur un créneau autorisé; le service vérifie la ligne, la variante, le véhicule et la disponibilité.
3. Le passager réserve un trajet publié ou dépose une demande pour une ligne et une date, avec une tranche horaire facultative. Sans préférence, les véhicules sont examinés par départ croissant; les demandes sont attribuées par ordre d'arrivée.
4. Une annulation avant le départ libère la place et déclenche l'attribution au prochain passager en attente.
5. Conducteur et passager confirment séparément la prise en charge. Le paiement en personne n'est enregistré qu'après les confirmations des deux parties.
6. Le passager termine sa réservation; la commande périodique clôture les trajets échus et expire les demandes dépassées.

Les migrations initialisent les paramètres et les tranches horaires hebdomadaires, les durées par défaut (120 minutes pour Leboudi, 90 minutes pour les autres lignes, plus 15 minutes d'embarquement) ainsi que les tarifs indicatifs : ECO 1 000, CONFORT 1 500, CONFORT PLUS 2 000 et PRESTIGE 2 500 FCFA. Les tarifs sont ajustables, mais les seuils 4–6, 7–10, 11–13 et 14–16 sont fixes. Les distances restent non renseignées si elles ne sont pas connues.

Le déploiement est préparé pour PostgreSQL, Render, Gunicorn et WhiteNoise; ni la base distante ni le transfert des données n'ont été exécutés. En production, `DJANGO_ENV=production` exige une clé secrète, PostgreSQL et des hôtes autorisés, puis active HTTPS, HSTS et les cookies sécurisés. Les photos de profil et de véhicule sont désactivées tant qu'un stockage média persistant externe n'est pas configuré.

## Présentation pédagogique de l'héritage

L'héritage UML est visible dans le code avec `Personne` et `Utilisateur`. Les profils `Conducteur` et `Passager` sont ensuite des associations 1-1, justifiées par la compatibilité avec l'authentification Django et par le besoin de conserver le compte utilisateur existant quand un rôle change. Cette distinction permet de présenter à la fois l'héritage et sa traduction relationnelle sans créer de tables dupliquant les attributs de compte.
