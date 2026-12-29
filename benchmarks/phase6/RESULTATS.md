# Phase 6 — Résultats observés

Campagne du 25 décembre 2026, sous Windows 11 : Intel Core i7‑1065G7,
4 cœurs / 8 processeurs logiques, 7,8 Gio de mémoire visible, PostgreSQL
18.6 et MongoDB 8.2.6. Paramètres dans [environnement.json](environnement.json).
Deux échauffements, dix mesures par cellule ; **médiane (étendue)** en ms.
L'étendue vaut maximum moins minimum. Les CSV donnent aussi l'écart-type.

## Jeu synthétique

| Opération | PostgreSQL avant | PostgreSQL après | MongoDB avant | MongoDB après |
|---|---:|---:|---:|---:|
| Insertion de 1 000 prêts | 27,424 (8,226) | 30,664 (13,018) | 22,792 (8,699) | 27,710 (11,163) |
| Recherche `Atlas 00` | 1,702 (1,527) | 1,315 (0,348) | 11,968 (1,687) | 3,524 (1,316) |
| Historique de l'adhérent 42 | 61,888 (110,049) | 0,371 (0,412) | 150,356 (22,223) | 0,863 (0,699) |
| Prêts par mois | 96,321 (75,833) | 141,852 (78,937) | 205,284 (112,808) | 200,126 (84,559) |

[Mesures brutes](synthetique/brut.csv) · [Résumé](synthetique/resume.csv) ·
[Plans](synthetique/plans.csv) · [Graphique comparatif](synthetique/comparaison.svg)

## Catalogue réel Folio

| Opération | PostgreSQL avant | PostgreSQL après | MongoDB avant | MongoDB après |
|---|---:|---:|---:|---:|
| Insertion de 1 000 prêts | 23,819 (3,388) | 67,020 (59,305) | 20,353 (4,827) | 60,080 (59,021) |
| Recherche `Harry Potter` | 1,132 (0,870) | 0,462 (0,444) | 9,434 (1,350) | 1,195 (1,081) |
| Historique de l'adhérent 42 | 46,278 (112,263) | 0,584 (0,597) | 141,404 (17,763) | 1,410 (0,465) |
| Prêts par mois | 85,152 (81,861) | 129,259 (75,383) | 196,519 (129,024) | 254,362 (199,031) |

[Mesures brutes](reel/brut.csv) · [Résumé](reel/resume.csv) ·
[Plans](reel/plans.csv) · [Graphique comparatif](reel/comparaison.svg)

## Ce que montrent les plans

- **Titre.** PostgreSQL passe de `Seq Scan` à un parcours bitmap qui
  exploite le GIN. Sur le catalogue réel, le plan estime une ligne alors
  que 18 sortent réellement : estimer et mesurer ne sont pas la même chose.
  MongoDB passe de 10 000 documents examinés à **18 documents / 19 clés** sur
  le réel ; sur le synthétique, il en examine **999 / 1 000**. Le gain dépend
  du préfixe, du nombre de résultats et du transfert des documents.
- **Historique.** Le moteur SQL choisit un parcours bitmap puis un tri ; il ne
  parcourt pas obligatoirement l'index composé dans l'ordre du tri. MongoDB
  remplace le parcours de 200 000 documents et le tri par un accès indexé
  qui examine **40 documents et 40 clés**. Les baisses d'aller-retour sont
  nettes sur les deux jeux.
- **Retards.** Sur le réel, PostgreSQL passe de 49,567 à 1,195 ms **dans
  ces deux plans serveur**. L'estimation après index (5 316) reste au-dessus
  des 2 000 lignes réelles. MongoDB passe de 200 000 documents examinés à
  2 000, et de 259 à 7 ms **dans ces plans**. Ce ne sont pas des médianes.
- **Agrégation mensuelle.** Les deux plans lisent toujours la collection ou
  la table entière : l'indexation ne dispense pas de compter les 200 000
  prêts. Les temps varient, et une hausse de la médiane ne prouve pas que les
  index ralentissent le calcul lui-même. Les plans MongoDB enregistrent le
  périmètre exposé comme celui du curseur pour cette agrégation.

## Coût et portée

L'espace des index, relevé avant les passages chronométrés, passe de
**11,65 à 26,33 Mio** en PostgreSQL et de **8,70 à 14,37 Mio** en
MongoDB sur le synthétique ; sur le réel, de **12,04 à 27,38 Mio** et de
**8,41 à 14,78 Mio** respectivement. Ces valeurs sont des tailles allouées
issues des moteurs, pas une comparaison de compression.

L'insertion validée est plus lente après ajout des index dans les quatre
couples jeu/moteur. Leur entretien est un coût attendu. Sur le réel,
l'étendue approche cependant 59 ms dans les deux moteurs après indexation,
et même l'agrégation sans gain d'index ralentit. L'ordre fixe des phases et
la variabilité du poste empêchent d'attribuer toute la hausse aux index.

Dans cette série, les médianes de lecture sont plus basses côté PostgreSQL ;
les médianes d'insertion sont plus basses côté MongoDB. Cela décrit **ce
protocole local**, pas une supériorité générale. Les mises en œuvre diffèrent
sur le stockage, les jeux d'index, les pilotes et les protocoles d'insertion.

## Contrôles

[Validation finale](validation.json) : intégrité, CRUD, commit/rollback,
concurrence sur la même copie et sur deux livres au plafond, FIFO,
réattribution et règles métier réussis. Avant chaque phase, les deux moteurs
ont donné les mêmes résultats pour les six requêtes de référence. La
recherche minutée renvoie 999 lignes synthétiques et 18 réelles, l'historique
40 prêts, l'agrégation 28 mois et la requête des retards 2 000 lignes.
Aucune base `m116` n'a été rechargée.

Le 26 décembre, les fichiers existants ont été contrôlés sans relancer
d'expérience : **320 mesures retenues, 64 échauffements, 16 plans JSON et
2 graphiques SVG**. Les médianes et la dispersion ont été recalculées à
partir des CSV bruts ; les valeurs des graphiques et des tableaux concordent.
Les effectifs et résultats métier sont identiques avant et après dans chaque
jeu, et les définitions des index d'intégrité sont conservées. L'échec du
premier contrôle venait de l'encodage du script transmis par PowerShell :
la clé JSON `résultat` était devenue `r?sultat`, sans altérer le fichier.

**Bases d’origine.** La campagne a ciblé uniquement `m116_test_pg` et
`m116_test_mongo`. Le contrôle du 26 décembre a comparé des copies isolées
des bases d’origine au relevé de phase 5, sans démarrer les instances
d’origine. Le schéma et les documents MongoDB concordent. Le schéma
PostgreSQL concorde aussi, mais les empreintes diffèrent pour
`activity_logs`, `copies`, `favorites`, `loans` et `reservations`.
Ce relevé ne permet pas de dater ni d’attribuer ces écarts ; il ne démontre
pas une modification par les benchmarks. Aucune restauration n’a été lancée.
