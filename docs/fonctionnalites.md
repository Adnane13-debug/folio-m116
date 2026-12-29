# Phase 4 — Matrice des fonctionnalités

**Lecture des tests.** « Parcours » désigne le test Streamlit avec des comptes
locaux distincts ; « Métier » désigne les mêmes appels et assertions sur les
deux bases ; « Scripts » désigne les démonstrations SQL et mongosh sans le site.
Les essais listés ont réussi sur les bases dédiées. Les bases Folio ne sont pas
utilisées par ces essais. Les manipulations dans Compass restent à reproduire
manuellement ; les scripts JavaScript ont été testés avec mongosh.

| Fonctionnalité | PostgreSQL | MongoDB | Résultat / vérification |
|---|---|---|---|
| Client · Connexion et déconnexion | En place | En place | Parcours : code d'un autre lecteur refusé, session ouverte et fermée |
| Client · Catalogue et recherche multicritère | Filtrage SQL | Filtrage par requête | Métier : auteur, titre, référence, catégorie et disponibilité |
| Client · Emprunter un livre disponible | Prêt en attente de remise | Prêt en attente de remise | Métier : demande, état, puis remise |
| Client · Réserver un livre indisponible | Transaction + unicité | Transaction + file embarquée | Métier et scripts : disponible refusé, doublon refusé |
| Client · Panier de réservations | Un titre par transaction | Un titre par transaction | Parcours : succès et échec partiels visibles ; échec conservé |
| Client · Annuler une réservation | Réattribution transactionnelle | Réattribution transactionnelle | Métier et scripts : libre en file et attribuée |
| Client · Position dans la file FIFO | Calcul sur l'ordre des réservations | Calcul sur l'ordre du tableau | Métier : rang et premier lecteur éligible |
| Client · Notifications de disponibilité | Calculées sur les données | Calculées sur les données | Parcours : exemplaire attribué visible au lecteur concerné |
| Client · Historique des emprunts | Relation prêts et pénalités | Prêt avec pénalité intégrée | Métier : retour, date de remise et pénalité conservés |
| Client · Paiement simulé | Mise à jour des impayés | Mise à jour des impayés | Parcours et métier : reçu et solde, aucun débit |
| Client · Note et avis | Note + texte, PK composée | Note + texte, index unique | Métier : texte relu et doublon refusé |
| Client · Prolonger un emprunt | 7 jours une fois | 7 jours une fois | Métier et scripts : accepté à temps ; refus avant remise, en retard, après renouvellement, si suspension, impayé ou file |
| Client · Livres favoris | Table avec PK composée | Tableau validé par livre | Métier et scripts : ajout, retrait, doublon et accès à autrui refusés |
| Admin · Tableau de bord statistique | Comptages et agrégats SQL | Comptages et pipelines | Parcours : accueil admin ; métier : résultats agrégés |
| Admin · Ajouter, modifier et supprimer des livres | CRUD avec FK | CRUD avec vérifications de références | Métier et scripts : écritures, suppression liée refusée |
| Admin · Gestion des exemplaires | Ajout et retrait protégés | Ajout et retrait protégés | Métier et scripts : exemplaire sans historique supprimé, autre refusé |
| Admin · Gestion des adhérents | Ajout, renommage et suppression | Ajout, renommage et suppression | Métier : compte modifié, suppression liée et réutilisation d'ID refusées |
| Admin · Suspendre ou réactiver un adhérent | État SQL | État documentaire | Métier : renouvellement bloqué, puis reprise possible |
| Admin · Gestion des emprunts et retours | Transactions et verrous | Transactions et écritures concurrentes | Parcours, métier et scripts : retour, pénalité et conflit concurrent |
| Admin · Confirmation du retrait physique | Remise et début de l'échéance | Remise et début de l'échéance | Métier et scripts : client refusé, admin accepté, double remise refusée |
| Admin · Gestion des réservations | Création et annulation par adhérent | Création et annulation par adhérent | Métier : lecture de la file, annulation admin et réattribution |
| Admin · Gestion des pénalités | Lecture et paiement simulé | Lecture et paiement simulé | Métier : montant de 6 MAD, paiement et historique soldé |
| Admin · Journal des activités | Table, écritures transactionnelles | Collection, écritures transactionnelles | Métier : actions et acteurs, pas de trace pour le renouvellement refusé |

## Vérification et schémas

- [PostgreSQL](../postgresql/README.md) et [MongoDB](../mongodb/README.md) :
  dictionnaires, contraintes, migrations et démonstrations autonomes.
- Les sources des schémas sont [modèle relationnel](modele.dot),
  [PostgreSQL](Architecture_PostgreSQL.dot) et
  [MongoDB](Architecture_MongoDB.dot). Les anciens PDF de soutenance restent
  des archives des phases précédentes.
- Depuis la racine : `./projet.ps1 cycle`, `./projet.ps1 cycle-mongo`, puis
  `./projet.ps1 integrite-test`. Le dernier compare le catalogue, les prêts,
  les exemplaires, les adhérents et les avis initiaux, puis rejoue les mêmes
  opérations finales sur les deux moteurs. Aucun benchmark n'est lancé.
- Les notifications sont des vues du statut courant et non des messages
  persistants. Le compte local est identifié par un code individuel, et le
  serveur n'accepte pas d'action client au nom d'un autre adhérent.

## Démonstration manuelle du site

Après une installation neuve ou une migration approuvée, générer des codes
de démonstration selon le [guide principal](../README.md). En lecteur,
rechercher un titre, demander un exemplaire libre, puis se déconnecter. En
bibliothécaire, confirmer la remise dans **Prêts et retours** et ouvrir le
**Journal des activités** dans **Gestion**. Revenir dans **Mes emprunts** pour
prolonger. Pour une réservation en file, faire un retour au comptoir, puis
annuler la réservation désormais attribuée et vérifier le prochain lecteur.
