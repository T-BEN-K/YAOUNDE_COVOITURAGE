# Itinéraires initiaux de Yaoundé Covoiturage

## Modèle et statut des données

Une **ligne** est directionnelle et relie deux destinations. Une **variante** est un parcours précis de cette ligne. L'ordre et les distances des arrêts sont portés par `VarianteEtape`, donc chaque variante conserve son propre tracé.

Les variantes actives sont consultables après sélection de la ligne. Leur statut indique ce que les sources établissent réellement :

- **Parcours cité dans le devoir** : le chemin est repris du document fourni, sans prétendre confirmer les arrêts effectivement desservis.
- **Axe routier officiel, arrêts à confirmer** : le corridor est corroboré par le MINTP, mais pas chaque étape.
- **À confirmer sur le terrain** : la variante provient d'une initialisation antérieure ou d'une inversion de sens non vérifiée.
- Les variantes automatiques non documentées les plus spéculatives sont **désactivées, non supprimées**. L'administration peut les vérifier puis les réactiver.

Aucune durée n'est enregistrée pour une variante : les sources consultées ne donnent pas de temps de circulation fiable en trafic yaoundéen. Les valeurs de distance déjà présentes dans l'ancienne base sont conservées, mais restent indicatives et non certifiées.

## Lignes et variantes conservées

Les étapes ci-dessous indiquent l'ordre enregistré. Les variantes marquées « désactivées » sont conservées dans la base et dans ce relevé pour préserver l'historique; elles ne sont pas proposées à un passager.

### Leboudi → Poste central

- **Option 1 — active, parcours cité dans le devoir** : Leboudi → Nkolbisson → Carrefour Meec → Mokolo → Poste central.
- Option 2 — désactivée, à vérifier : Leboudi → Nkolbisson → Carrefour Meec → Marché Melen → Poste central.
- Option 3 — désactivée, à vérifier : Leboudi → Carrefour Tsimi → Carrefour Meec → Marché Melen → Poste central.

### Poste central → Leboudi

- **Option 1 — active, à confirmer** : Poste central → Mokolo → Carrefour Meec → Nkolbisson → Leboudi.
- Option 2 — désactivée, à vérifier : Poste central → Marché Melen → Carrefour Meec → Nkolbisson → Leboudi.
- Option 3 — désactivée, à vérifier : Poste central → Marché Melen → Carrefour Meec → Carrefour Tsimi → Leboudi.

La première variante reprend l'inversion stockée antérieurement; les sens uniques et le service réel n'ont pas été vérifiés indépendamment.

### Nomayos → Poste central

- **Option 1 — active, parcours cité dans la demande** : Nomayos → Mendong → Carrefour Biyem-Assi → Obili → Melen → Carrefour EMIA → Poste centrale.
- **Via Jouvence (cahier des charges) — active, parcours cité dans la demande** : Nomayos → Mendong → Montée Jouvence → Rond-point Express → Biyem-Assi → Obili → Melen → Carrefour EMIA → Poste centrale.
- Option 2 — désactivée, à vérifier : Nomayos → Mendong → Montée Jouvence → Rond-point Express → Acacias → Biyem-Assi → Obili → Melen → Carrefour EMIA → Poste centrale.
- Option 3 — désactivée, à vérifier : Nomayos → Raccordement N3 → Mvan → Nsam → Mvog-Mbi → Poste centrale.

L'ancienne Option 2 contient « Acacias », absent du parcours fourni dans la demande; elle n'a pas été réécrite, mais désactivée jusqu'à vérification.

### Poste central → Nomayos

- **Option 1 — active, à confirmer** : Poste central → Carrefour EMIA → Melen → Obili → Carrefour Biyem-Assi → Mendong → Nomayos.
- **Via Jouvence (retour à confirmer) — active, à confirmer** : Poste centrale → Carrefour EMIA → Melen → Obili → Biyem-Assi → Rond-point Express → Montée Jouvence → Mendong → Nomayos.
- Option 2 — désactivée, à vérifier : Poste central → Carrefour EMIA → Melen → Obili → Biyem-Assi → Acacias → Rond-point Express → Montée Jouvence → Mendong → Nomayos.
- Option 3 — désactivée, à vérifier : Poste central → Mvog-Mbi → Nsam → Mvan → Raccordement N3 → Nomayos.

Les variantes de retour sont des inversions de données antérieures; elles ne sont pas annoncées comme des parcours confirmés.

### Soa → Poste central

- **Option 1 — active, à confirmer** : Soa → Emana → Carrefour Etoudi → Nlongkak → Warda → Poste centrale.
- Option 2 — désactivée, à vérifier : Soa → Emana → Omnisports → Essos → Elig-Edzoa → Poste centrale.
- Option 3 — désactivée, à vérifier : Soa → Emana → Etoudi → Bata Nlongkak → Warda → Poste centrale.

### Poste central → Soa

- **Option 1 — active, à confirmer** : Poste centrale → Warda → Nlongkak → Carrefour Etoudi → Emana → Soa.
- Option 2 — désactivée, à vérifier : Poste centrale → Elig-Edzoa → Essos → Omnisports → Emana → Soa.
- Option 3 — désactivée, à vérifier : Poste centrale → Warda → Bata Nlongkak → Etoudi → Emana → Soa.

### Mbankomo → Poste central

- **Option 1 — active, axe officiel, arrêts à confirmer** : Mbankomo → N3 → Mvan → Nsam → Mvog-Mbi → Poste centrale.
- Option 2 — désactivée, à vérifier : Mbankomo → N3 → Mvan → Carrefour Coron → Mvog-Mbi → Poste centrale.
- Option 3 — désactivée, à vérifier : Mbankomo → N3 → Mvan → Brasseries → Coron → Mvog-Mbi → Poste centrale.

### Poste central → Mbankomo

- **Option 1 — active, à confirmer** : Poste centrale → Mvog-Mbi → Nsam → Mvan → N3 → Mbankomo.
- Option 2 — désactivée, à vérifier : Poste centrale → Mvog-Mbi → Carrefour Coron → Mvan → N3 → Mbankomo.
- Option 3 — désactivée, à vérifier : Poste centrale → Mvog-Mbi → Coron → Brasseries → Mvan → N3 → Mbankomo.

## Sources et limites de vérification

1. **Document du devoir fourni dans la conversation** : il donne le parcours Leboudi → Nkolbisson → Carrefour Meec → Mokolo → Poste central. Les deux parcours Nomayos de référence viennent du cahier des charges transmis avec la demande.
2. **MINTP — axe N3** : [Route Nationale N°3, ouvrage sur le tronçon Yaoundé–Pont de Ndoupè](https://mintp.cm/index.php?cntnt01articleid=1008&cntnt01returnid=29&cntnt01showtemplate=false&hl=fr&mact=News%2Ccntnt01%2Cprint%2C0). Cette source confirme le numéro de l'axe national, pas les arrêts Mvan, Nsam ou Mvog-Mbi.
3. **MINTP — Nkolbisson / Okola** : [travaux entre Nkolbisson–Okola et Carrefour Ekékam–Monatélé](https://mintp.cm/fr/news/1430/25/Departement-de-la-Lekie-des-travaux-d-entretien-prevus-entre-Nkolbisson---Okola-et-Carrefour-Ekekam---Monatele). Cela ne suffit pas à valider tout le parcours Leboudi–Poste central.
4. **MINTP — Soa / R0124** : [route Awae–Esse–Soa](https://mintp.cm/fr/news/1856/24/Route-Awae-Esse-Soa-la-mobilisation-materielle-de-l-entreprise-permet-une-avancee-simultanee-des-travaux-sur-les-deux-sections). La source confirme un axe menant à Soa, pas la séquence urbaine complète par Emana, Etoudi ou Nlongkak.
5. **OpenStreetMap Nominatim** : recherches de [Soa](https://nominatim.openstreetmap.org/search?format=jsonv2&q=Soa%2C%20Cameroon), [Nomayos](https://nominatim.openstreetmap.org/search?format=jsonv2&q=Nomayos%2C%20Cameroon), [Mbankomo](https://nominatim.openstreetmap.org/search?format=jsonv2&q=Mbankomo%2C%20Cameroon), [Poste Centrale](https://nominatim.openstreetmap.org/search?format=jsonv2&q=Poste%20Centrale%2C%20Yaounde%2C%20Cameroon) et [Carrefour EMIA](https://nominatim.openstreetmap.org/search?format=jsonv2&q=Carrefour%20EMIA%2C%20Yaounde%2C%20Cameroon). Ces données géolocalisent des lieux; elles ne prouvent pas qu'un véhicule de covoiturage les dessert.
6. **OSRM / OpenStreetMap** : les points cartographiques Soa–Poste central, Nomayos–Poste central et Mbankomo–Poste central ont des continuités routières calculables (respectivement environ 18,7 km, 19,2 km et 20,6 km dans les requêtes effectuées). Ces distances de points-centres ne sont pas attribuées aux variantes, et le temps OSRM n'est pas présenté comme temps de circulation réel. Voir [documentation OSRM Route Service](https://project-osrm.org/docs/v5.24.0/api/#route-service).

La recherche du site [MINTP](https://mintp.cm/) a aussi affiché une référence N22 sur des sections du corridor Olama–Kribi (note SND30 du 20 mars 2025). Le numéro **N22 n'est donc pas attribué** aux variantes Nomayos dans l'application sans document officiel accessible qui établisse explicitement cette correspondance locale. De même, R0105 n'est pas utilisé comme étiquette certaine du parcours Leboudi.

## Durées, administration et persistance

- Les durées de variante restent vides tant qu'une source fiable ne les justifie pas; les horaires opérationnels de ligne ne sont pas des temps de parcours cartographiques.
- L'administrateur peut modifier l'ordre dans la page **Gestion des variantes** (une étape par ligne), désactiver ou réactiver une variante et documenter sa source. Un compte Django staff peut aussi gérer les distances de segment dans l'admin intégré.
- Une migration additive transporte l'ordre et les distances enregistrés vers les relations de variante. Elle conserve les variantes et données existantes; aucune ligne ni réservation n'est supprimée.
- Chaque nouvelle réservation enregistre un instantané JSON de la ligne, de la variante, des étapes, de la distance, de la durée, du statut et de la source. Les réservations antérieures sont renseignées par migration afin que les modifications ultérieures n'altèrent pas leur parcours historique.
