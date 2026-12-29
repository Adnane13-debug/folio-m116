# Démonstration en 12 minutes

Avant de commencer, préparer un jeu de démonstration séparé : ne pas réinitialiser la base Folio. Pour les écrans, ouvrir Folio sur un jeu initial de démonstration ; pour les essais SQL, suivre le [guide PostgreSQL](../postgresql/README.md). Ouvrir aussi le [graphique historique](../benchmarks/archives/decembre23/medianes.png) et le [rapport final archivé](archives/rapport_final.pdf), qui présentent les mesures historiques.

## 0 à 2 min • Le modèle

« Un livre est une édition. Un exemplaire est l’objet que je prête. » Montrer le MLD et mongodb/exemples.json. Chercher The Hunger Games de Suzanne Collins dans Jeunesse & BD, genre Ados. Montrer les numéros 1, 2 et 3. Expliquer pourquoi la recherche porte sur le titre mais le prêt sur la copie.

## 2 à 4 min • Prêt et erreur

Utiliser le compte admin@folio.test avec le code individuel généré selon le
[guide principal](../README.md). Aller dans **Prêts et retours > Emprunt**,
lecteur 10, copie 1, date du 23/12/2026. Lire l'échéance. Refaire avec le lecteur
11 et montrer le refus : deux utilisateurs ne peuvent pas obtenir la même copie.

## 4 à 6 min • Réservation et retour

Dans une fenêtre privée, se connecter avec le code individuel du lecteur 42,
chercher Harry Potter: Film Wizardry (livre 2001), ajouter au panier puis
confirmer. Dans **Prêts et retours**, enregistrer le retour de la copie 6001
par le lecteur 1 au 23/12/2026. Montrer la notification du lecteur 42.
Confirmer ensuite la remise pour le lecteur 42 au comptoir. Pour une pénalité,
rendre la copie 1 du lecteur 10 le 09/01/2027, afficher 6 MAD et essayer de lui
prêter une autre copie. Se connecter avec le code individuel du lecteur 10
et simuler le règlement dans **Mes emprunts**.

## 6 à 8 min • Isolation

Rejouer [le scénario SQL](../postgresql/10_concurrence.sql) sur la copie 301 du petit jeu. Laisser B attendre quelques secondes. Montrer le verrou puis valider A. B voit la copie sortie, n'insère rien et termine par ROLLBACK.

## 8 à 10 min • Modèle documentaire

Ouvrir le [schéma MongoDB actuel](Architecture_MongoDB.dot) et [exemples.json](../mongodb/exemples.json). Montrer les copies embarquées et la file dans le livre. Présenter le regroupement par bookId et les [résultats historiques](../benchmarks/archives/decembre23/top.json). Les fichiers de comparaison décrivent le jeu initial, avant les actions de démonstration.

## 10 à 12 min • Mesures et conclusion

Ouvrir les plans avanttitre.json et aprestitre.json et le graphique. Suivre les lignes examinées, puis la médiane. « L’historique filtre un seul adhérent. Le calcul par mois lit tous les prêts. Les index occupent aussi de la place et chaque insertion doit les mettre à jour. » Terminer par un choix motivé selon l’usage.

## Captures à réaliser par le groupe

1. Démarrage local dans le terminal et page Accueil dans le navigateur.
2. Catalogue filtré et numéros des copies.
3. Prêt réussi et refus du deuxième lecteur.
4. Copie réservée après retour, puis pénalité et blocage.
5. Deux terminaux avec attente, COMMIT et insertion refusée dans B (zéro ligne).
6. Résultats PostgreSQL et MongoDB du classement sur jeu réinitialisé.
7. Plans avant et après indexation, graphique et fin du cycle local.

Masquer les chemins personnels et identifiants. Insérer les captures locales légendées dans le document Word si souhaité.
