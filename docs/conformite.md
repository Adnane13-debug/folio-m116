# Correspondance avec le cahier des charges

Les résultats comparatifs archivés viennent d'essais antérieurs sous Linux. Pour rejouer PostgreSQL indépendamment, voir le [guide PostgreSQL](../postgresql/README.md). Les mesures historiques n'ont pas été régénérées.

Les rapports cités ci-dessous figurent dans [archives/](archives/). Pour l'état final des bases, consulter le [guide étudiant](GUIDE_ETUDIANT.md).

La [matrice de la phase 4](fonctionnalites.md) documente les fonctionnalités finales, leur mise en œuvre dans les deux bases et les essais dédiés.

| Section | Exigence | Pièce ou preuve | État |
|---|---|---|---|
| 1 | Contexte et objectifs | rapport_conception, rapport_final | Documenté |
| 2.1–2 | Ouvrages, copies, adhérents | app/interface.py, app/service.py, tests/regles.py | Vérifié |
| 2.3–5 | Prêt, retour, réservation, retard et dette | postgresql/04_emprunt.sql à 06_reservation.sql, app/postgres.py, tests/regles.py | Vérifié |
| 2.6 | Catalogue multicritère | app/interface.py, tests/parite.py | Écran et lectures vérifiés, saisie manuelle à répéter |
| 3.1 | Tables, attributs, types, PK, FK, CHECK, MLD et dictionnaire | postgresql/01_creation.sql, 02_contraintes.sql, rapport_conception | Vérifié et documenté |
| 3.2 | Quatre collections, exemples et choix | mongodb/schema.json, exemples.json, rapport_conception | Vérifié et documenté |
| 4 | Quatre règles imposées et règles supplémentaires | Tableau des contrôles dans les deux rapports, tests/regles.py | Vérifié |
| 5.1–3 | Transactions et unicité | postgresql/02_contraintes.sql, app/postgres.py | Vérifié |
| 5.4–5 | ISBN, titre, lecteur, échéance, état et plans | postgresql/01_creation.sql, 08_index.sql, 11_plans.sql | Plans exécutés sur le petit jeu |
| 5.6–7 | Reconstruction, chargement et requêtes | reset.py, data/seed.py, postgresql/03_insertion.sql, 07_requetes.sql | Vérifié sur m116_test_pg |
| 5.1 scénarios | COMMIT, ROLLBACK, concurrence, code et états | postgresql/09_acid.sql, 10_concurrence.sql, tests/postgresql.py | Deux connexions vérifiées automatiquement |
| 6.1–2 | Métadonnées, auteurs, tags, comparaison | mongodb/exemples.json et rapport_conception | Documenté |
| 6.3–7 | CRUD, projection, opérateurs, index et agrégations | mongodb/03_crud.js, 07_requetes.js à 09_index.js | Reproductible sur m116_test_mongo |
| 7 | Catalogue, retards, top 10, mois, historique, pipelines | postgresql/07_requetes.sql, mongodb/07_requetes.js et 08_agregations.js, tests/parite.py | Comparaison historique conservée |
| 8.1 | Plans SQL et index composite | postgresql/08_index.sql, 11_plans.sql | Plans exécutés, mesures historiques conservées |
| 8.2 | Index composé MongoDB et compteurs | mongodb/09_index.js, 12_plans.js, benchmarks/mesure.py | Plans reproductibles, mesures historiques conservées |
| 8.3 | Écritures, espace, entretien | benchmarks/archives/decembre23/avantindex.json, apresindex.json, rapport_final | Mesuré et discuté |
| 9 et 12 | Machine commune, volumes, paramètres, quatre opérations, échauffement, répétitions, médianes et dispersion | machine.json, brut.csv, resume.csv, medianes.png et rapport_final | Vérifié |
| 10 | SGBD, interface et scripts | local.py, app/, postgresql/, mongodb/ | Deux cycles indépendants |
| 11 | Groupe, six livrables et présentation | rapports Word et PDF, scripts, jeu reproductible, benchmarks, demonstration.md | Noms, répartition et passage oral à compléter |
| 14 | Données fictives, base vierge, sorties, justification, cas d’erreur et comparaison | cycle.py, benchmarks/archives/decembre23/execution.txt, rapport_final, demonstration.md | Cycle vérifié, captures à réaliser |
| 15.1–5 | Relations, documents, ACID, index et choix du moteur | rapport_final, synthèse | Documenté |

## Barème de la section 13

| Critère | Points possibles | Preuve | État |
|---|---:|---|---|
| Besoins et modélisation | 3 | rapport_conception, modele.png | Documenté |
| PostgreSQL et requêtes | 3 | postgresql/, tests/postgresql.py | Vérifié |
| Transactions et concurrence | 3 | tests/regles.py, execution.txt, concurrence.md | Vérifié automatiquement |
| MongoDB, CRUD et modèle | 4 | mongodb/, app/service.py | Vérifié |
| Indexation et optimisation | 2 | Plans et rapport_final | Vérifié |
| Agrégations, essais et comparaison | 3 | benchmarks/, tests/ | Vérifié |
| Rapport, démonstration et partage | 2 | docs/ | Démonstration et répartition à finaliser |

## Version Folio

Les contrôles du catalogue et des parcours sont dans benchmarks/archives/decembre23/execution.txt. Les deux moteurs sont testés séparément. Le lancement avec PowerShell et les captures du poste Windows restent à vérifier.
