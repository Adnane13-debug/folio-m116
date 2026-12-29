# Guide de soutenance

## Parcours des fichiers

- cahier_des_charges.pdf est la référence. consignes.txt en est une extraction de lecture, certaines ligatures peuvent manquer. README.md explique le démarrage. CODEX.md sert au contrôle local.
- local.py démarre et arrête les serveurs dédiés. projet.ps1 prépare Python. .env.example configure le stockage hors de la vue du lecteur et .gitignore protège les données locales.
- reset.py recharge uniquement PostgreSQL sur m116_test_pg. cycle.py orchestre les essais PostgreSQL sans réécrire les mesures historiques. Les fichiers __init__.py identifient les modules Python.
- app/db.py ouvre les connexions. app/service.py réunit les opérations de gestion et les transactions MongoDB. app/interface.py affiche les écrans et transforme les exceptions en messages.
- Le [guide PostgreSQL](../postgresql/README.md) donne l'ordre des scripts, le chargement fictif, les transactions, la concurrence et les plans. Les démonstrations se jouent sur `m116_test_pg`, sans application.
- data/seed.py génère les lignes et les charge par COPY. data/mongo.py les convertit en documents et crée les index. Aucun téléchargement de données personnelles.
- Le [guide MongoDB](../mongodb/README.md) décrit les exemples BSON, la création, le CRUD, les transactions et les plans. Les démonstrations se jouent sur `m116_test_mongo`, sans application.
- tests/integrite.py rapproche les données et les dates, tests/parite.py compare les résultats triés, tests/regles.py provoque les erreurs prévues, le blocage SQL.
- [Les résultats historiques](../benchmarks/archives/decembre23/) sont séparés de la [phase finale](../benchmarks/phase6/RESULTATS.md). Dans les archives, brut.csv garde les essais, resume.csv les statistiques, machine.json décrit l’environnement, execution.txt garde les contrôles, medianes.png compare les médianes. Les JSON avant/apres contiennent les plans et tailles. Les six autres résultats portent le nom de la requête.
- docs/modele.dot décrit les relations et modele.png les affiche. rapports.py écrit les rapports de conception et de bilan en Word puis utilise LibreOffice pour les PDF. demonstration.md donne le déroulé, concurrence.md détaille les deux sessions et conformite.md rapproche le travail du barème.

## Questions probables

**Pourquoi ne pas enregistrer seulement un nombre de copies ?** Il faut connaître l’objet retourné et son historique. Un compteur ne dit pas qui détient chaque exemplaire.

**Pourquoi deux protections sur le prêt ?** Le verrou sert à prendre une décision cohérente. L’index partiel interdit physiquement une deuxième ligne active, même en cas d’oubli du contrôle.

**Pourquoi ne pas mettre UNIQUE sur copy_id tout seul ?** Cela interdirait aussi les prêts successifs de la même copie après retour.

**Quelle différence entre date dépassée et dette ?** L’interface estime le montant pendant le prêt. Une pénalité impayée est créée au retour tardif. La simulation de paiement solde les dettes.

**Que veut dire ACID ?** Atomicité, tout est validé ou annulé. Cohérence, les règles restent vraies. Isolation, les opérations concurrentes ne créent pas de double prêt dans notre scénario. Durabilité, le moteur conserve le résultat validé selon ses garanties de journalisation.

**Pourquoi un replica set à un seul nœud ?** Il permet les transactions MongoDB sur plusieurs documents en local. Il ne fournit aucune redondance.

**Pourquoi ne pas mettre tous les prêts dans le livre ?** L’historique grandit sans limite et un lecteur emprunte plusieurs titres. Une collection séparée facilite sa consultation.

**Pourquoi le compteur version sur le lecteur ?** Deux prêts simultanés de livres différents peuvent lire le même nombre de prêts. Écrire le document partagé déclenche un conflit et une nouvelle tentative de la transaction.

**Pourquoi un temps nul dans explain ?** Une mesure en millisecondes entières peut masquer une fraction de milliseconde. On examine aussi les clés, les documents et la médiane client.

**Pourquoi conserver des index au départ ?** Retirer les index uniques changerait les garanties. Le test retire uniquement les index facultatifs.

**Pourquoi les deux bases diffèrent-elles après un clic ?** Elles servent à comparer deux solutions indépendantes. Les charger depuis une source commune garantit un départ identique. Une synchronisation distribuée sortirait du périmètre.

## Régénération facultative

Sur une machine avec Python, Graphviz (dot) et LibreOffice (soffice) dans le PATH, installer les dépendances de [requirements.txt](requirements.txt) puis lancer `python docs/rapports.py` à la racine. Cette commande remplace les rapports de [docs/archives](archives/) et le graphique. Elle suppose le protocole et les versions de référence. Après une nouvelle mesure, réviser le texte sur la machine, les versions, la nature du déploiement, les plans et les conclusions avant remise. Compléter ensuite les noms et la répartition dans Word et réexporter.

## Complément Folio

Le point d’entrée est app/interface.py. app/hero.html et app/style.css donnent le bandeau et le style. app/couvertures contient les vignettes de l’accueil. app/lectures.py harmonise les résultats des deux moteurs. data/catalogue.py prépare le fichier catalogue.csv. La classification suit les tags décrits dans data/SOURCE.md et data/LICENSE.txt. empreintes.txt permet de comparer les fichiers source. tests/folio.py vérifie les deux services et les indicateurs. tests/parcours.py teste la navigation, les connexions, le panier, le retour, les avis de retrait et le paiement sur un jeu vierge, avec chaque moteur. .vscode contient les tâches de lancement et les extensions conseillées. AGENTS.md et CODEX.md guident la vérification locale.

**Pourquoi un panier sans prix ?** La réservation est gratuite. Le panier prépare plusieurs demandes avant de les envoyer. Seules les pénalités sont payées en simulation. Chaque ligne a sa propre transaction. Une demande refusée reste dans le panier.

**Comment arrive la notification ?** Le retour affecte la copie au premier lecteur. L’écran interroge périodiquement les réservations de ce lecteur et affiche le lieu et les horaires. Une réservation affectée reste visible tant que le retrait n’a pas été enregistré.

**Les données sont-elles réelles ?** Les livres sont issus de Goodbooks-10k. Les utilisateurs, notes, stocks et mouvements restent fictifs. Un titre sans ISBN fiable reçoit une référence interne. Le catalogue chargé en mémoire accélère les filtres après la première ouverture. Les mesures du préfixe Harry Potter concernent les requêtes directes et ne chronomètrent pas le navigateur.
