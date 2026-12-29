# Folio M116 — PostgreSQL sans application

Le catalogue réel reste dans Folio. Les scripts SQL utilisent soit les données
déjà chargées, soit un petit jeu fictif qui ne nécessite ni Python ni MongoDB.

## Modèle relationnel

| Table | Rôle | Clés |
|---|---|---|
| `authors`, `categories` | Auteurs et catégories | PK `id` automatique ; nom unique |
| `books` | Notices du catalogue | PK `id` ; ISBN/référence unique ; FK vers `categories` |
| `book_authors` | Association livres–auteurs (N–N) | PK composée des deux FK |
| `copies` | Exemplaires et état | PK `id` ; FK vers `books` |
| `members` | Adhérents et suspension | PK `id` |
| `loans` | Prêts, échéances et retours | PK `id` automatique ; FK vers `copies` et `members` |
| `reservations` | File d'attente d'un ouvrage | PK `id` automatique ; FK vers `books`, `members` et vers le couple exemplaire–livre |
| `penalties` | Montant et paiement simulé | `loan_id` est à la fois PK et FK : au plus une pénalité par prêt |
| `reviews` | Note de 1 à 5 | PK composée des FK adhérent et livre |
| `favorites` | Favoris, datés par `added_at` | PK composée des FK adhérent et livre |
| `activity_logs` | `actor`, `action`, `description`, `created_at` | PK `id` automatique ; l'auteur reste dans l'historique |

En phase 4, `loans.renewed` (booléen) indique une prolongation et
`loans.collected_at` (date, nullable) enregistre la remise. L'échéance vaut
14 jours après la remise, ou 21 après prolongation. `reviews.comment` est
facultatif (chaîne vide par défaut) et limité à 1 000 caractères.

PostgreSQL impose les relations, la durée de prêt (14 jours, ou 21 après prolongation), les notes,
l'unicité des réservations par adhérent et livre et **un seul prêt actif par
exemplaire** (index unique partiel). Une réservation sans copie est en attente ;
si une copie est attribuée, elle doit appartenir au livre réservé.
Les ID déjà attribués ne sont pas changés.

## Démonstration dans pgAdmin

1. Créer une base **vierge** `m116_test_pg` (depuis la base de maintenance :
   `CREATE DATABASE m116_test_pg;`). Ouvrir un Query Tool **sur cette base**.
2. Ouvrir et exécuter dans l'ordre [01](01_creation.sql), [02](02_contraintes.sql)
   et [03](03_insertion.sql), puis [13](13_fonctionnalites.sql) dans un bloc
   `BEGIN; … COMMIT;`. La copie 101 est libre, 201 est sortie, 301 est libre.
3. Exécuter [04](04_emprunt.sql), [05](05_retour.sql), puis [06](06_reservation.sql).
   **04** valide le prêt de 101 et passe la copie à « sorti ». **05** clôt ce
   prêt à temps et rend la copie libre. **06** met l'adhérent 102 en attente
   pour le livre 201 (`copy_id IS NULL`).
4. Dans [09](09_acid.sql), sélectionner le premier bloc jusqu'à l'erreur de
   doublon, puis exécuter séparément `ROLLBACK` et les vérifications. La copie
   101 reste libre et son prêt historique reste clos.
5. Ouvrir **deux** Query Tools sur la même base. Dans [10](10_concurrence.sql),
   exécuter A1 dans A, B1 dans B, A2 dans A, puis B2 dans B. B attend le
   verrou du livre. Après le commit de A, B relit « sorti » sous
   `READ COMMITTED` et n'insère rien. Un seul prêt reste actif.
6. Exécuter [07](07_requetes.sql) pour les six lectures. Les filtres sont
   réglés sur le catalogue réel : pour le jeu fictif, utiliser au besoin
   « Camille Essai », « Romans de démonstration » et le lecteur 101.
7. Exécuter [14](14_fonctionnalites_demo.sql) une fois : gestion, recherche,
   avis, favoris, remise, prolongation, annulation, réattribution et paiement.

En **psql**, depuis la racine du projet, après création de la base :

```sh
psql -d m116_test_pg -v ON_ERROR_STOP=1 -1 -f postgresql/01_creation.sql -f postgresql/02_contraintes.sql
psql -d m116_test_pg -v ON_ERROR_STOP=1 -f postgresql/03_insertion.sql
psql -d m116_test_pg -v ON_ERROR_STOP=1 -1 -f postgresql/13_fonctionnalites.sql
psql -d m116_test_pg -v ON_ERROR_STOP=1 -f postgresql/04_emprunt.sql -f postgresql/05_retour.sql -f postgresql/06_reservation.sql -f postgresql/14_fonctionnalites_demo.sql
psql -d m116_test_pg
```

Dans la session interactive, rejouer [09](09_acid.sql) par blocs, comme dans
pgAdmin : l'échec est attendu et doit être suivi d'un rollback. Pour
[10](10_concurrence.sql), utiliser deux terminaux. Ne pas rejouer les insertions
sur les mêmes données : les exemples supposent un jeu initial vierge.

## Transactions et plans

Les démonstrations SQL montrent des **cas ciblés** sur des données connues.
Elles ne remplacent pas les parcours complets. Le service Python coordonne les
contrôles de suspension, impayés, trois prêts maximum, retour tardif et priorité
FIFO. Il verrouille dans l'ordre livre → adhérent → exemplaire → prêt ; les
écritures liées sont validées ou annulées ensemble. Aucune fonction stockée ni
aucun déclencheur n'est requis.

L'annulation d'une réservation attribuée transfère la copie au premier lecteur
éligible ; une personne bloquée garde sa place. Le renouvellement est interdit
avant remise, après échéance, après une première prolongation, si le compte est
bloqué ou si un autre lecteur attend. Les clés étrangères empêchent de supprimer
une donnée liée à l'historique. Le journal est écrit avec le mouvement, dans la
même transaction.

Pour comparer les plans, exécuter [11](11_plans.sql) avant l'ajout des index de
recherche, puis exécuter [08](08_index.sql), `ANALYZE;` et à nouveau
[11](11_plans.sql). Les index de contraintes restent en place dans les deux
cas. Les index composés commencent par le lecteur ou l'état, utilisés en
égalité, puis les colonnes de tri ou de plage. Le petit jeu peut favoriser un
parcours séquentiel : utiliser le catalogue réel sur une base de test pour
mesurer un effet, sans conclure à partir d'un seul plan.

**Captures utiles :** PK/FK et index partiel, état avant/après commit et
rollback, fenêtre B en attente, puis résultat final de A et B, plans
avant/après et volumes utilisés.

## Folio et base existante

- `projet.ps1 setup` ouvre le site sans créer de schéma ni charger de données.
- `projet.ps1 init-pg` charge le catalogue réel **seulement si le schéma
  `biblio` est absent** ; sinon la création échoue sans recharger.
- Sur une **ancienne** base Folio, ne pas lancer les scripts 01 à 03.
  Arrêter l'application, connecter pgAdmin à la bonne base et exécuter une
  seule fois [12](12_migration.sql), ou utiliser
  `psql -d m116 -v ON_ERROR_STOP=1 -f postgresql/12_migration.sql`.
  La migration recale les identifiants automatiques au-delà des ID existants,
  ajoute la clé étrangère et retire l'ancienne fonction. Si une réservation
  incohérente existe, la migration échoue sans modifier les données. Pour la
  repérer : joindre `biblio.reservations` à `biblio.copies` par
  `reservations.copy_id = copies.id` et filtrer les `book_id` différents.
- `projet.ps1 cycle` lance les vérifications PostgreSQL sur le cluster de test
  local (port 55433, base `m116_test_pg`) ; `projet.ps1 parcours` ne rejoue que
  le parcours Streamlit. Aucun de ces deux modes ne démarre MongoDB.

**Migration phase 4, après accord seulement :** si la phase 2 est encore en
attente, appliquer d'abord [12](12_migration.sql). Sur l'ancienne base,
exécuter ensuite `psql -d m116 -v ON_ERROR_STOP=1 -1 -f postgresql/13_fonctionnalites.sql`.
Dans pgAdmin, encadrer [13](13_fonctionnalites.sql) avec `BEGIN;` et
`COMMIT;`. Les anciens prêts sont considérés comme remis à leur date de
départ, sans modification des identifiants ni des échéances.
