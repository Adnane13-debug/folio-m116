# Folio M116 — MongoDB sans application

## Les collections

| Collection | Contenu |
|---|---|
| `books` | Notice, ISBN ou référence locale, auteurs, catégories et tags. `copies` contient les exemplaires et leur état ; `queue` contient les réservations dans leur ordre d'arrivée. Une réservation en attente a `copyId: null`. |
| `members` | Nom, suspension et compteur technique `version`. `favorites` est un tableau facultatif : `bookId` entier, `addedAt` date BSON, un élément par livre. |
| `loans` | Identifiants, état, dates et pénalité. `renewed` booléen indique 21 jours au lieu de 14. `collectedAt` est la date de remise, ou `null` si elle est en attente. Un champ absent sur un prêt historique équivaut à la date de départ. |
| `reviews` | Références vers livre et lecteur, note de 1 à 5 et `comment` facultatif, limité à 1 000 caractères. |
| `activity_logs` | `_id` automatique, `actor`, `action`, `description` et `createdAt` en date BSON ; pas de données de paiement. |

[exemples.json](exemples.json) contient un document de chaque collection en
JSON étendu : `$date` représente une date BSON et `$oid` un ObjectId.
Les auteurs et catégories sont des noms **embarqués** pour lire une fiche
sans jointure. Avec des références, un renommage se ferait en un seul endroit,
mais il faudrait relire les documents liés. Les exemplaires et la file sont
embarqués dans le livre pour modifier leur état ensemble. Les prêts et avis,
qui s'accumulent, sont séparés ; une pénalité reste dans son prêt.
Le modèle métier correspond à PostgreSQL, sans synchronisation automatique.

[schema.json](schema.json) contrôle les types, les états, les notes, la durée
de 14 ou 21 jours et la cohérence des dates. Les index uniques protègent les ISBN, les
identifiants d'exemplaire **entre documents**, les couples lecteur–livre des avis
et les prêts actifs par exemplaire. MongoDB n'a pas de clé étrangère entre
collections ; le service vérifie les références, les doublons dans une file et
les identifiants d'exemplaires ajoutés dans un même livre.

## Démarrer le replica set de démonstration

Les transactions exigent un replica set. Utiliser une instance locale dédiée
(ici, port 27029), **pas** les fichiers ni la base `m116` de Folio. Depuis la
racine du projet, avec `mongod` et `mongosh` accessibles :

```powershell
New-Item -ItemType Directory -Force .folio/demo-mongodb
mongod --dbpath .folio/demo-mongodb --bind_ip localhost --port 27029 --replSet rs0
```

Laisser ce terminal ouvert. Depuis un deuxième terminal, initialiser le
replica set une seule fois :

```powershell
mongosh 'mongodb://localhost:27029/admin?directConnection=true'
```

```javascript
rs.initiate({_id: "rs0", members: [{_id: 0, host: "localhost:27029"}]})
exit
```

Puis ouvrir la base de démonstration :

```powershell
mongosh 'mongodb://localhost:27029/m116_test_mongo?replicaSet=rs0'
```

Attendre que la session indique `primary`. Le petit jeu est indépendant du
catalogue réel et ne demande ni Python, ni Streamlit, ni PostgreSQL.

## Ordre des scripts

Dans mongosh, à partir de la racine de Folio, exécuter les commandes dans cet ordre :

```javascript
use m116_test_mongo
load("mongodb/01_creation.js")
load("mongodb/02_insertion.js")
load("mongodb/03_crud.js")
load("mongodb/04_emprunt.js")
load("mongodb/06_reservation.js")
load("mongodb/05_retour.js")
load("mongodb/11_rollback.js")
load("mongodb/07_requetes.js")
load("mongodb/08_agregations.js")
load("mongodb/12_plans.js")
load("mongodb/09_index.js")
load("mongodb/12_plans.js")
load("mongodb/14_fonctionnalites_demo.js")
```

- **01–03** : créer les collections et leurs protections, insérer le petit jeu,
  puis jouer le CRUD. Le CRUD se termine par un abandon pour ne pas changer le jeu.
- **04** : la copie 101 passe de libre à sortie ; le prêt est visible après commit.
- **06, puis 05** : les lecteurs 101 et 102 attendent le livre 201. Au retour de
  la copie 201, le premier reçoit la copie, le second attend toujours ; la
  pénalité du lecteur 103 est de 6 MAD. Le prêt de 101 est rendu à temps.
- **11** : une note invalide provoque l'abandon. La copie 601 redevient libre
  du point de vue de la session suivante, sans prêt ni avis créé.
- **07–09, 12** : requêtes, agrégations et plans. Les cinq lectures obligatoires
  et le total par catégorie sont répartis entre 07 et 08. Les paramètres de 07
  sont ceux du petit jeu ; changer l'auteur, la catégorie ou l'adhérent pour le
  catalogue réel.
- **14** : gestion, favoris et avis, remise, prolongation, réattribution,
  paiement et journal, sur des références supplémentaires du jeu fictif.

**Compass :** connecter l'URI ci-dessus, ouvrir le shell intégré puis exécuter
`use m116_test_mongo`. Si `load()` n'est pas disponible, coller le contenu de
chaque script dans le même ordre. Avant de coller 01, saisir
`const schemasFolio =` suivi de l'objet entier de [schema.json](schema.json),
puis valider. Avant 04 (ou 10 dans une autre session), coller
[transactions.js](transactions.js) une seule fois : les scripts détectent
alors les opérations déjà chargées et n'appellent pas `load()`.

## Transactions et concurrence

Chaque opération lit et écrit via la même session. `startTransaction` ouvre
l'opération, `commitTransaction` valide tout et `abortTransaction` annule tout.
Les commandes `$set`, `$push` et `$pull` modifient uniquement les champs concernés.
Dans `copies.$.status`, le `$` cible l'exemplaire trouvé par le filtre.
Le retour attribue la copie au premier lecteur sans exemplaire dans la file.
Un `$inc` sur le lecteur crée un conflit entre deux opérations qui tentent
d'emprunter pour ce lecteur en même temps, même sur des livres différents.
Après un conflit temporaire, PyMongo rejoue toute la transaction et revérifie
la disponibilité et la limite de trois prêts. Le shell permet de voir le conflit
puis de relancer manuellement.

Le prêt en attente de remise immobilise la copie et compte dans le plafond
de trois. Les retards sont calculés après la remise. Une réservation attribuée
et annulée libère la copie pour le premier lecteur éligible. Les suppressions
avec historique ou documents liés sont refusées ; le journal est validé dans la
même transaction que le mouvement.

Dans **deux sessions** sur la même base, charger [10_concurrence.js](10_concurrence.js)
après 02. Exécuter :

| Étape | Même exemplaire | Même adhérent, déjà à deux prêts |
|---|---|---|
| A prépare sans valider | `commencerFolio(101, 301)` | `commencerFolio(105, 401)` |
| B essaie, reçoit un conflit | `tenterFolio(102, 301)` | `tenterFolio(105, 402)` |
| A valide | `finirFolio()` | `finirFolio()` |
| B réessaie | Copie 301 indisponible | Limite de trois prêts, copie 402 encore libre |

Vérifier avec `db.loans.find({copyId:301,status:"actif"})` et
`db.loans.countDocuments({memberId:105,status:"actif"})` : un seul prêt pour
la copie, trois prêts pour le lecteur.

## Index et captures

`COLLSCAN` parcourt la collection ; `IXSCAN` parcourt un index.
`totalDocsExamined` compte les documents lus, `totalKeysExamined` les clés
d'index parcourues. L'index composé commence par l'égalité
(`memberId` ou `status`), avant la date et l'identifiant de tri.
Le petit jeu peut rester en collection scan : ce n'est pas une mesure de
performance. Comparer les plans avant et après 09 sans retirer les index
d'intégrité. Ne pas remplacer les résultats historiques par ce test.

Captures suggérées : quatre exemples BSON ; prêt avant/après commit ; copie
libre après rollback ; file avant/après retour ; conflit dans B et comptage
final ; listes d'index et compteurs des plans.

## Application Folio

`projet.ps1 init-mongo` initialise explicitement une **base vierge** avec le
catalogue réel. La commande refuse tout chargement si une collection existe.
`projet.ps1 setup` utilise la base existante si `FOLIO_MOTEUR=mongo`, sans
l'initialiser.
`projet.ps1 cycle-mongo` utilise un autre répertoire et le port 27028,
recrée uniquement `m116_test_mongo`, rejoue les scripts avec mongosh et teste
l'application. Les résultats comparatifs existants ne sont pas modifiés.

**Migration phase 4, après accord seulement :** depuis la racine, sur le
replica set Folio en cours d'exécution, sélectionner explicitement `m116` :

```powershell
mongosh 'mongodb://localhost:27027/m116?replicaSet=rs0' --file mongodb/13_fonctionnalites.js
```

Le script actualise les validateurs et crée le journal si nécessaire, sans
modifier ni supprimer de documents historiques. Dans Compass, utiliser
`use m116`, puis injecter `schemasFolio` et coller le script comme pour 01.
