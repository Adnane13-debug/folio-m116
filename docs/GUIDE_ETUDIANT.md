# Folio M116 — Guide étudiant des bases de données

## Deux réalisations indépendantes

Folio gère le même métier de deux façons. PostgreSQL sépare les données en
tables reliées par des clés étrangères. MongoDB regroupe dans un document ce
que l'on consulte ou modifie ensemble. L'application choisit **un seul moteur**
au démarrage ; elle ne synchronise pas les bases. Deux comptes ayant le même
identifiant dans les jeux initiaux peuvent donc avoir des historiques
différents après utilisation.

Les démonstrations ne nécessitent ni Streamlit ni Python. Suivre le
[guide PostgreSQL](../postgresql/README.md) dans pgAdmin ou psql sur
`m116_test_pg`, ou le [guide MongoDB](../mongodb/README.md) dans mongosh
ou le shell de Compass sur `m116_test_mongo`. MongoDB doit être lancé en
replica set pour les transactions.

Dans les bases Folio vérifiées en phase 5, les migrations sont déjà appliquées.
Ne pas rejouer les scripts de création ou de migration sur ces bases. Utiliser
les bases de test pour les démonstrations avec écritures.

## PostgreSQL — dictionnaire du schéma `biblio`

PK = clé primaire, FK = clé étrangère, U = unique. Sauf mention
« nullable », les champs ci-dessous sont obligatoires. Une PK composée rend
obligatoires toutes ses colonnes.

| Table | Attributs et types | Clés et règles |
|---|---|---|
| `authors` | `id integer`, `name text` | PK `id`, identité automatique ; U `name` |
| `categories` | `id integer`, `name text` | PK `id`, identité automatique ; U `name` |
| `books` | `id integer`, `isbn text`, `title text`, `category_id integer`, `tags text[]` | PK `id` ; U `isbn` ; FK `category_id → categories.id`. L'ISBN peut être une référence locale. |
| `book_authors` | `book_id integer`, `author_id integer` | PK composée `(book_id, author_id)` ; FK vers `books.id` et `authors.id` |
| `copies` | `id integer`, `book_id integer`, `status text` | PK `id` ; FK vers `books.id` ; U `(id, book_id)` pour la FK composée des réservations ; état `libre`, `sorti` ou `reserve`, par défaut `libre` |
| `members` | `id integer`, `name text`, `suspended boolean` | PK `id` ; suspension par défaut `false` |
| `loans` | `id bigint`, `copy_id integer`, `member_id integer`, `start_date date`, `due_date date`, `returned date` nullable, `status text` calculé, `renewed boolean`, `collected_at date` nullable | PK `id`, identité automatique ; FK vers `copies.id` et `members.id`. État calculé `actif` si pas de retour, sinon `clos`. Un seul prêt actif par copie ; échéance à 14 jours, ou à 21 si prolongé ; remise et retour contrôlés. `renewed` vaut `false` par défaut. |
| `reservations` | `id bigint`, `book_id integer`, `member_id integer`, `copy_id integer` nullable | PK `id`, identité automatique et ordre FIFO ; FK ouvrage et adhérent ; FK `(copy_id, book_id) → copies(id, book_id)` ; U `(member_id, book_id)` et U `copy_id` si attribué |
| `penalties` | `loan_id bigint`, `amount integer`, `paid boolean` | `loan_id` est PK et FK vers `loans.id` ; montant positif et pair ; paiement par défaut `false` |
| `reviews` | `member_id integer`, `book_id integer`, `rating integer`, `comment text` | PK composée `(member_id, book_id)` ; FK vers `members.id` et `books.id` ; note de 1 à 5 ; texte de 0 à 1 000 caractères, vide par défaut |
| `favorites` | `member_id integer`, `book_id integer`, `added_at timestamptz` | PK composée `(member_id, book_id)` ; FK vers `members.id` et `books.id` ; date par défaut : instant de la transaction |
| `activity_logs` | `id bigint`, `actor text`, `action text`, `description text`, `created_at timestamptz` | PK `id`, identité automatique ; auteur conservé comme texte, sans FK ; date automatique |

Les relations principales sont **1 → 0..N** pour catégorie–ouvrages,
ouvrage–exemplaires, exemplaire–prêts et adhérent–prêts. Les ouvrages et
auteurs sont **N ↔ N** via `book_authors`. Les avis, favoris et réservations
relient chacun un adhérent à un ouvrage ; un même couple apparaît au plus
une fois par table. Un prêt a **0 ou 1** pénalité. Une réservation a **0 ou 1**
exemplaire et une copie n'est attribuée qu'à une réservation à la fois.
Quand `copy_id` est NULL, l'adhérent attend une attribution.

## MongoDB — dictionnaire et exemples

Les exemples ci-dessous décrivent le même petit scénario fictif. En JSON
étendu, `$date` représente une date BSON. Les identifiants du catalogue et des
adhérents sont des entiers BSON. Les prêts chargés historiquement peuvent
porter un `_id` numérique ; les nouveaux prêts, avis et évènements reçoivent
normalement un ObjectId automatique.

**`books`** : `_id`, `isbn` et `title` ; tableaux de chaînes `authors`,
`categories`, `tags` ; tableau `copies` de couples `id` entier et `status`
texte ; tableau FIFO `queue` de couples `memberId` entier et `copyId` entier
ou nul. Le compteur technique `version` peut apparaître lors d'une opération
qui doit verrouiller logiquement le livre.

```json
{
  "_id": 201,
  "isbn": "DEMO-201",
  "title": "La file",
  "authors": ["Camille Essai"],
  "categories": ["Romans de démonstration"],
  "tags": ["demo"],
  "copies": [{"id": 201, "status": "reserve"}],
  "queue": [{"memberId": 102, "copyId": 201}]
}
```

**`members`** : `_id` entier, `name` texte, `suspended` booléen ; `version`
facultatif pour les conflits d'écriture et `favorites` facultatif, tableau de
couples `bookId` entier, `addedAt` date BSON. Un livre apparaît au plus une fois.

```json
{
  "_id": 102,
  "name": "Yanis",
  "suspended": false,
  "version": 1,
  "favorites": [{"bookId": 201, "addedAt": {"$date": "2026-12-02T09:00:00Z"}}]
}
```

**`loans`** : `_id` ; `bookId`, `copyId`, `memberId` entiers ; `start`,
`due`, `returned` dates BSON (retour nullable) ; `status` actif ou clos,
`amount` entier non négatif, `paid` booléen. `renewed` est un booléen
facultatif. `collectedAt` est une date BSON, NULL pour une remise en attente.
Son absence dans un ancien document signifie « remis à la date de départ ».

```json
{
  "_id": 701,
  "bookId": 201,
  "copyId": 201,
  "memberId": 103,
  "start": {"$date": "2026-12-01T00:00:00Z"},
  "due": {"$date": "2026-12-15T00:00:00Z"},
  "returned": {"$date": "2026-12-18T00:00:00Z"},
  "collectedAt": {"$date": "2026-12-01T00:00:00Z"},
  "renewed": false,
  "status": "clos",
  "amount": 6,
  "paid": false
}
```

**`reviews`** : `_id`, `memberId` et `bookId` entiers pour les
références, `rating` entier de 1 à 5 et `comment` facultatif jusqu'à
1 000 caractères.

```json
{
  "_id": {"$oid": "6b2bebd0d73c9ecf226cc3b9"},
  "memberId": 103,
  "bookId": 201,
  "rating": 4,
  "comment": "Une lecture utile."
}
```

**`activity_logs`** : `_id`, `actor`, `action` et `description` textes,
`createdAt` date BSON. Le journal ne contient ni secret ni donnée bancaire.

```json
{
  "_id": {"$oid": "6b2bebd0d73c9ecf226cc3ba"},
  "actor": "admin",
  "action": "retour",
  "description": "Retour de la copie 201",
  "createdAt": {"$date": "2026-12-18T10:00:00Z"}
}
```

### Correspondance entre les moteurs

| PostgreSQL | MongoDB | Pourquoi ? |
|---|---|---|
| `books`, `categories`, `authors`, `book_authors` | `books`, avec auteurs et catégories embarqués | Une fiche se lit sans jointure ; un renommage global serait plus simple avec une référence. |
| `copies`, `reservations` | `books.copies[]`, `books.queue[]` | Lire l'état d'un titre et gérer sa file dans le même document. |
| `members`, `favorites` | `members`, `members.favorites[]` | Les favoris sont liés à un seul lecteur et référencent les titres par leur ID. |
| `loans`, `penalties` | `loans`, pénalité embarquée | Les prêts s'accumulent séparément ; une pénalité appartient à un seul prêt. |
| `reviews` | `reviews` | Les avis s'accumulent séparément ; ils référencent le livre et l'adhérent. |
| `activity_logs` | `activity_logs` | Historique des opérations, indépendant de l'existence future de l'acteur. |

Une référence MongoDB est un identifiant, **pas** une clé étrangère. Le
service vérifie que la cible existe et bloque la suppression de données
encore utilisées. Un index unique sur `copies.id` empêche un doublon entre
deux documents livres ; le service empêche un doublon à l'intérieur du même
tableau. Folio affecte une catégorie principale par ouvrage dans les deux
moteurs ; MongoDB la garde dans un tableau. Le validateur de favoris compare
le nombre d'entrées au nombre
d'identifiants distincts. Le validateur de prêts utilise `$jsonSchema` pour
les types et `$expr` pour relier les dates, l'état, la remise et la durée.

## Transactions et règles métier

- **Prêt et remise.** Un emprunt nécessite une copie disponible ou attribuée au
  bon lecteur. La demande immobilise la copie et compte dans le plafond de trois
  prêts actifs. Seul le comptoir confirme la remise ; les 14 jours partent de
  cette date. Un adhérent suspendu ou ayant un impayé ne peut pas emprunter.
- **Retour et file.** Le retour ferme le prêt, calcule 2 MAD par jour de retard
  et attribue la copie au premier lecteur éligible, ou la remet en rayon.
  Une annulation après attribution propose la copie au lecteur éligible suivant.
  Les personnes sautées pour suspension, impayé ou plafond atteint gardent leur
  rang. La réservation est limitée aux ouvrages indisponibles ayant des copies.
- **Prolongation.** Une seule prolongation ajoute sept jours. Elle est refusée
  avant la remise, après l'échéance, si un autre lecteur attend, si le compte est
  bloqué ou si le prêt a déjà été prolongé.
- **Paiement, avis et intégrité.** Le paiement marque les pénalités comme payées,
  sans données bancaires. Les clés et index empêchent les doublons ; le service
  protège aussi les historiques contre la suppression et vérifie l'identité du
  lecteur sur les opérations privées. Les notifications reflètent l'état de la
  base. Le panier valide chaque titre séparément et affiche les refus conservés.

**PostgreSQL :** `BEGIN` ouvre la transaction ; `SELECT … FOR UPDATE` verrouille
les lignes du livre, de l'adhérent, de la copie et du prêt dans cet ordre.
`COMMIT` valide les écritures liées ; `ROLLBACK` les annule. Un second prêt sur
la même copie attend, relit son nouvel état puis est refusé. L'index unique
partiel reste la protection directe même si un client contourne le service.

**MongoDB :** `startTransaction`, `commitTransaction` et `abortTransaction`
encadrent les commandes sur une session. `$set`, `$push` et `$pull` ciblent
les champs modifiés. Deux emprunts du même adhérent écrivent tous deux son
compteur `version`, même sur deux livres différents : le conflit empêche
d'attribuer un quatrième prêt à partir d'un ancien comptage. PyMongo rejoue les
conflits transitoires ; la démonstration shell affiche le conflit et fait
réessayer. Le mouvement et son écriture dans le journal réussissent ou échouent
ensemble dans les deux moteurs.

## Requêtes, index et audit des scripts

- **Catalogue** par auteur et catégorie, avec filtre de disponibilité :
  jointures et `EXISTS` en SQL ; recherche dans les tableaux embarqués en MongoDB.
- **Retards** : filtrer les prêts actifs et remis dont l'échéance est dépassée,
  puis trier par échéance. **Historique** : filtrer par adhérent et trier par date.
- **Top 10, prêts mensuels et par catégorie** : jointures et `GROUP BY` en SQL ;
  `$match`, `$group`, `$lookup`, `$sort`, `$project` et `$limit` selon
  le résultat recherché. Les requêtes sont dans
  [07_requetes.sql](../postgresql/07_requetes.sql),
  [07_requetes.js](../mongodb/07_requetes.js) et
  [08_agregations.js](../mongodb/08_agregations.js).

PostgreSQL conserve les index de PK et d'unicité, le titre en GIN trigrammes,
les exemplaires par livre, les favoris par livre, l'historique par lecteur
puis date et les retards par état puis échéance. MongoDB indexe ISBN,
titre, catégorie, identité de copie, couple avis, historique et retards.
Les deux moteurs gardent un index unique partiel pour les prêts actifs.
Dans un index composé, mettre en tête le champ filtré par égalité est utile
avant le tri ou la plage de dates.

[11_plans.sql](../postgresql/11_plans.sql) et [12_plans.js](../mongodb/12_plans.js)
montrent les plans. Un parcours séquentiel ou `COLLSCAN` lit la collection ;
`IXSCAN` parcourt un index. Lire à la fois les lignes ou documents examinés,
les clés parcourues et le temps. Un petit jeu peut favoriser un parcours
séquentiel. Ce contrôle n'est pas un benchmark comparatif.

Les scripts actifs se trouvent dans [postgresql](../postgresql/) et
[mongodb](../mongodb/). Ils donnent les prérequis, les cas d'échec volontaires
et les étapes à sélectionner dans deux sessions pour la concurrence.
Le schéma applicatif n'utilise ni fonction ou procédure stockée de prêt, ni
déclencheur utilisateur. `pg_trgm` est une extension d'indexation, distincte
de la logique métier. L'ancien dossier `sql/` ne contient plus de script
actif ; les instantanés ZIP historiques ne sont pas des entrées d'exécution.

## Démarrer et vérifier sous Windows

Dans PowerShell, depuis la racine du projet, **arrêter Folio avant de changer
de moteur**. Garder seulement la ligne correspondant au moteur choisi :

```powershell
(Get-Content .env) -replace '^FOLIO_MOTEUR=.*$', 'FOLIO_MOTEUR=postgres' | Set-Content -Encoding UTF8 .env
(Get-Content .env) -replace '^FOLIO_MOTEUR=.*$', 'FOLIO_MOTEUR=mongo' | Set-Content -Encoding UTF8 .env
powershell -NoProfile -ExecutionPolicy Bypass -File .\projet.ps1 setup
```

Ouvrir `http://127.0.0.1:8502`. Si le port est pris, définir par exemple
`$env:FOLIO_WEB_PORT = '8503'` avant de lancer Folio. Pour arrêter, revenir
au terminal de lancement et appuyer sur **Ctrl+C**, puis attendre l'arrêt
du serveur. Ne pas supprimer un verrou ni arrêter un autre service.

Pour ouvrir les outils depuis un second PowerShell :

```powershell
& "$env:ProgramFiles\PostgreSQL\18\pgAdmin 4\runtime\pgAdmin4.exe"
& "$env:LOCALAPPDATA\MongoDBCompass\MongoDBCompass.exe"
```

- pgAdmin : hôte `127.0.0.1`, port `55432`, base `m116`, utilisateur
  `postgres`. Le secret d'installation est conservé localement dans
  `.folio/secret` ; ne l'afficher ni dans une capture ni dans un rapport.
- Compass : URI locale `mongodb://localhost:27027/m116?replicaSet=rs0`.
  Démarrer Folio sur MongoDB avant de connecter Compass.

Les codes sont individuels. Pour obtenir ou renouveler le code d'un
lecteur existant, ou celui de l'administrateur, utiliser :

```powershell
.\.venv\Scripts\python.exe -m app.acces 42
.\.venv\Scripts\python.exe -m app.acces admin
```

Se connecter avec `lecteur42@folio.test` ou `admin@folio.test` et le code
affiché localement à la création. Pour créer un autre lecteur, l'inscrire
d'abord dans **Gestion** avec un identifiant disponible, puis générer le code
pour cet identifiant. Ne pas partager le fichier de codes ni le terminal
contenant un code. La [matrice de validation](fonctionnalites.md) détaille
les parcours manuels. Aucun benchmark comparatif n'est nécessaire.

## Sauvegardes et restauration de contrôle

Les fichiers de phase 5 sont sous `.folio/sauvegardes/phase5-20261225`.
Le rapport `controle.json` y conserve les effectifs, les empreintes SHA-256 et
les détails de schéma. Les sauvegardes contiennent des données du projet :
les garder localement. Les exemples ci-dessous restaurent dans une **autre**
base ou un autre répertoire ; ne jamais les lancer sur une base active.

**PostgreSQL.** Le fichier `m116-postgresql.dump` est un export logique
`pg_dump` au format custom. Depuis PowerShell, avec l'instance PostgreSQL
locale démarrée :

```powershell
$pg = "$env:ProgramFiles\PostgreSQL\18\bin"
$sauvegarde = ".folio\sauvegardes\phase5-20261225\m116-postgresql.dump"
& "$pg\pg_restore.exe" --list $sauvegarde
& "$pg\createdb.exe" -h 127.0.0.1 -p 55432 -U postgres -W m116_restaurer_controle
if ($LASTEXITCODE -ne 0) { throw "La base de restauration doit être neuve." }
& "$pg\pg_restore.exe" --exit-on-error -h 127.0.0.1 -p 55432 -U postgres -W -d m116_restaurer_controle $sauvegarde
```

Dans la base restaurée, vérifier le schéma `biblio`, les effectifs et les clés
avec le rapport. Elle représente l'état **avant** migration.

**MongoDB.** Le fichier `m116-mongodb-dbpath.tar.gz` contient le répertoire
WiredTiger de l'instance dédiée, copié après arrêt. Ce n'est pas un export
`mongodump`. Pour relire la copie, utiliser MongoDB 8.2 et un répertoire neuf :

```powershell
$copie = ".folio\restauration-mongo-controle"
if (Test-Path -LiteralPath $copie) { throw "Choisir un répertoire neuf." }
New-Item -ItemType Directory -Path $copie | Out-Null
tar.exe -xzf ".folio\sauvegardes\phase5-20261225\m116-mongodb-dbpath.tar.gz" -C $copie
if ($LASTEXITCODE -ne 0) { throw "Extraction échouée." }
& "$env:ProgramFiles\MongoDB\Server\8.2\bin\mongod.exe" --dbpath "$copie\mongo" --bind_ip 127.0.0.1 --port 27029
```

Dans un second terminal, ouvrir `mongosh 'mongodb://127.0.0.1:27029/m116?directConnection=true'`.
Vérifier par exemple `db.books.countDocuments({})` et `db.books.getIndexes()`.
Cette copie tourne en mode autonome pour lecture et contrôle, pas pour les
transactions. Pour une reprise opérationnelle du replica set, restaurer sur
une instance isolée avec le nom de replica set et le port consignés, sans
écraser le répertoire original. Arrêter la copie de contrôle avec **Ctrl+C**.
