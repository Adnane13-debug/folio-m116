# Folio M116 — Comparaison PostgreSQL et MongoDB

## Reproduire l’expérience

Depuis la racine de Folio, après avoir arrêté l'application :

```powershell
.\projet.ps1 validation-bench
.\projet.ps1 benchmarks
.\.venv\Scripts\python.exe -m benchmarks.graphiques
```

Le premier ordre rejoue les contrôles métier et les démonstrations SQL et
mongosh, sans interface. Le deuxième recharge **uniquement**
`m116_test_pg` et `m116_test_mongo`. Il produit les mesures dans
[phase6/](phase6/), sans remplacer les [résultats historiques](archives/decembre23/).
Le troisième lit les CSV et recrée les figures. Ni la base PostgreSQL `m116`
ni la base MongoDB `m116` n'est utilisée. Ne pas démarrer le site pendant les
mesures. Les versions, la machine et les réglages sont consignés dans
[environnement.json](phase6/environnement.json).
Les tableaux comparatifs, graphiques et l'interprétation sont disponibles dans
[RESULTATS.md](phase6/RESULTATS.md).

## Jeux et mesures

Le cahier des charges (§10 et §12) exige un jeu synthétique cohérent et
assez grand pour observer l’indexation, sans fixer de minimum numérique.
Les deux jeux séparés utilisent le même volume par moteur :
**10 000 ouvrages, 30 000 exemplaires, 5 000 adhérents, 200 000 prêts et
20 000 avis**. Le jeu synthétique fabrique les titres `Atlas` et les auteurs ;
le jeu **réel** réutilise les titres du catalogue Folio. Les personnes,
prêts et avis restent fictifs. La graine est 116 ; la date des retards est
le 23 décembre 2026. Avant **chaque phase**, le script contrôle les
effectifs, les données logiques et les résultats des six requêtes métier.

1. Pour un jeu donné, charger une base neuve dans chaque moteur. Mesurer
   **avant** les index d'optimisation. Conserver PK, index uniques,
   validateurs, FK et unicité du prêt actif. Les deux jeux et phases sont
   rechargés séparément, pour ne pas réutiliser les tables ayant subi les
   insertions et suppressions de la phase précédente.
2. En phase **après**, charger les mêmes données puis créer les index
   d'optimisation. PostgreSQL exécute `ANALYZE` dans les deux phases.
   Aucun `hint` ni réglage ne force l'usage d'un index.
3. Mesurer quatre opérations : **insertion de 1 000 prêts**, **recherche
   de préfixe**, **historique de l'adhérent 42**, **prêts par mois**. Le
   préfixe est sensible à la casse dans les deux moteurs : `Atlas 00` ou
   `Harry Potter`. La recherche compare le même ensemble ; l'historique
   et l'agrégation comparent aussi l'ordre.
4. Pour chaque opération et moteur : deux échauffements non comptés, puis
   dix répétitions. Alterner le premier moteur à chaque tour. Le client et
   les deux serveurs tournent sur la même machine, en boucle locale. Les
   lectures chronomètrent la requête **et** la récupération de toutes les
   lignes. Les CSV donnent médiane, minimum, maximum, étendue (max – min)
   et écart-type d'échantillon, en **millisecondes**.

### Insertion comparable

Le même lot logique de prêts historiques valides est préparé hors mesure.
PostgreSQL utilise `COPY` dans une transaction explicite, avec `fsync` et
`synchronous_commit` actifs. MongoDB utilise `insert_many` dans une
transaction explicite avec `w: "majority", j: true`. Le chronomètre démarre
avant l'ouverture de la transaction et s'arrête **après** confirmation du
commit dans les deux cas. Le lot validé est comparé avant les mesures.
Les suppressions de nettoyage ne sont pas chronométrées ; le nombre de
lignes supprimées et le retour aux volumes initiaux sont contrôlés. MongoDB
est un replica set **à un seul membre** : l'écriture journalisée est
comparable à une confirmation locale, pas à une réplication multi-machine.
Les protocoles `COPY` et `insert_many` restent différents. La connexion SQL
est réutilisée ; l'ouverture de la session du pilote MongoDB fait partie de
son aller-retour d'insertion. Les plans sont des observations séparées,
effectuées avant les chronos échauffés, pas une seconde série de médianes.

### Index et plans

- **Titre :** PostgreSQL utilise un GIN trigrammes pour `LIKE`. MongoDB
  utilise un index ordonné sur `title` pour le préfixe ancré et sensible
  à la casse. Un filtre peu sélectif peut justifier un parcours complet.
- **Historique :** index composés `(member_id, start_date DESC, id DESC)`
  et `{memberId: 1, start: -1, _id: -1}`. L'égalité sur l'adhérent vient
  en premier, puis les deux clés du tri.
- **Retards :** l'égalité d'état précède la plage d'échéances et l'ID de
  départage. Le contrôle du retrait reste un filtre. Cette requête a un
  plan, mais ne fait pas partie des quatre chronos applicatifs.
- **Prêts par mois :** il faut lire tous les prêts ; ne pas attendre qu'un
  index sur l'historique ou le titre accélère ce calcul.

Les scripts [08_index.sql](../postgresql/08_index.sql) et
[09_index.js](../mongodb/09_index.js) contiennent les créations étudiées.
Le CSV `plans.csv` résume les plans ; les JSON `plan_*.json` conservent les
plans complets. PostgreSQL : comparer `Seq Scan`, parcours d'index ou bitmap,
`Plan Rows` et `Actual Rows` (attention à `Actual Loops`), puis
`Planning Time`, `Execution Time` et les tampons. MongoDB : lire le plan
**gagnant**, `COLLSCAN` ou `IXSCAN`, puis `totalDocsExamined`,
`totalKeysExamined` et `executionTimeMillis`. `0 ms` signifie une
résolution du compteur à la milliseconde, pas un coût nul. Pour l'agrégation,
si le serveur ne donne que le temps du curseur, le CSV le précise.
Ces temps serveur sont des observations séparées, pas les médianes Python.

## Montrer les requêtes dans pgAdmin et mongosh

Pour consulter le dernier jeu complet de la campagne, rouvrir les serveurs
de **test seulement** après la fin des mesures. PostgreSQL : serveur local
sur le port 55433, répertoire `.folio/test-postgresql/pg`, base
`m116_test_pg`, secret du **cluster de test**. MongoDB : port 27028,
répertoire `.folio/test-mongodb/mongo`, replica set `rs0`, base
`m116_test_mongo`. Par exemple, dans des terminaux séparés :

```powershell
$pg = "$env:ProgramFiles\PostgreSQL\18\bin"
& "$pg\pg_ctl.exe" -D .folio/test-postgresql/pg -l .folio/test-postgresql/pg.log -o '-h 127.0.0.1 -p 55433' -w start
& "$env:ProgramFiles\MongoDB\Server\8.2\bin\mongod.exe" --dbpath .folio/test-mongodb/mongo --bind_ip 127.0.0.1 --port 27028 --replSet rs0 --wiredTigerCacheSizeGB 0.3
```

Arrêter PostgreSQL avec `pg_ctl -D .folio/test-postgresql/pg -m fast -w stop`
et MongoDB avec **Ctrl+C** dans son terminal. Le dernier état est **après
indexation** ; utiliser les plans sauvegardés pour montrer l'état avant.
Pour refaire la création manuellement, partir d'une base de test préparée
sans les index de recherche. Ne supprimer aucun index d'intégrité.

**pgAdmin**, dans Query Tool sur `m116_test_pg` :

```sql
SET search_path = biblio, public;
EXPLAIN SELECT id, title FROM books WHERE title LIKE 'Harry Potter%';
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, title FROM books WHERE title LIKE 'Harry Potter%';
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, copy_id, start_date, due_date, returned
FROM loans WHERE member_id = 42 ORDER BY start_date DESC, id DESC;
EXPLAIN (ANALYZE, BUFFERS)
SELECT to_char(start_date, 'YYYY-MM') AS mois, count(*)
FROM loans GROUP BY mois ORDER BY mois;
```

**mongosh ou shell de Compass**, sur le même jeu :

```javascript
use m116_test_mongo
db.books.getIndexes()
db.loans.getIndexes()
db.books.find({title: /^Harry Potter/}, {title: 1}).explain("executionStats")
db.loans.find({memberId: 42}, {copyId: 1, start: 1, due: 1, returned: 1})
  .sort({start: -1, _id: -1}).explain("executionStats")
db.loans.explain("executionStats").aggregate([
  {$group: {_id: {$dateToString: {date: "$start", format: "%Y-%m"}}, n: {$sum: 1}}},
  {$sort: {_id: 1}}
])
```

Sur le jeu synthétique, remplacer `Harry Potter` par `Atlas 00`.
Pour la soutenance, prévoir une capture des effectifs, une des index, puis
les plans **avant et après** de la recherche et de l'historique. Montrer
aussi le plan de l'agrégation, le tableau des médianes et une exécution du
test concurrent. Les fichiers de résultats sont des exports réels ; ce guide
ne fournit pas de capture d'écran fabriquée.

## Limites

Il s'agit d'une machine et d'un volume par jeu, en cache échauffé, sans
charge concurrente imposée pendant les chronos. Les moteurs ne partagent
ni le même moteur de stockage, ni le même cache, ni le même protocole
d'insertion. L'ordre avant/après n'est pas randomisé. Le nettoyage hors
mesure peut laisser du travail de maintenance et des pages réutilisables ;
il ne remet pas à zéro l'état physique entre tours. La capacité multi-nœud,
les temps réseau distants et les performances en production ne sont pas
évalués. Les conclusions portent uniquement sur ces scénarios.
