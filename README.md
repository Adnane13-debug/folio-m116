# Folio • bibliothèque universitaire M116

Cette version démarre directement sur le poste. Les serveurs sont isolés dans le dossier .folio. Ouvrir le dossier Folio dans VS Code et travailler depuis sa racine. Aucun compte web réel n’est nécessaire.

## Première installation sous Windows

1. Installer [Python 3.12](https://www.python.org/downloads/windows/) avec le lanceur py. Vérifier avec `py -3.12 --version`.
2. Installer les binaires de [PostgreSQL 17](https://www.postgresql.org/download/windows/) avec les outils en ligne de commande et l’extension pg_trgm (contrib). Le lanceur cherche initdb, pg_ctl et postgres dans le PATH ou dans Program Files/PostgreSQL/17/bin. Ne pas utiliser un serveur distant.
3. Installer [MongoDB Community Server 7](https://www.mongodb.com/try/download/community) avec mongod.exe. MongoDB Compass seul ne suffit pas. Le lanceur cherche dans le PATH ou Program Files/MongoDB/Server/7.0/bin. Les services Windows par défaut ne sont pas utilisés. Si votre machine manque de mémoire, évitez de lancer des serveurs supplémentaires inutiles.
4. Extraire le dossier dans un emplacement local accessible en écriture. Pour utiliser les mêmes fichiers sous Linux, installer les binaires dans le PATH et préparer un environnement Python avec requirements.txt.
5. Dans VS Code, Ctrl+Maj+B lance la tâche Folio. Autre possibilité, utiliser PowerShell depuis ce dossier.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\projet.ps1 setup
```

Le lancement normal ne charge ni ne réinitialise de données. Sur une nouvelle installation, utiliser d'abord `init-pg` ou `init-mongo` selon le moteur. Pour une ancienne base PostgreSQL, voir la migration dans le [guide PostgreSQL](postgresql/README.md). Ouvrir http://127.0.0.1:8502 et arrêter avec Ctrl+C. Le site utilise 8502, PostgreSQL 55432 et MongoDB 27027.

## Comptes de démonstration

Les anciens codes partagés ne fonctionnent plus. Générer un code distinct pour
chaque compte de démonstration après création de l'environnement local :

```powershell
.\.venv\Scripts\python.exe -m app.acces admin
.\.venv\Scripts\python.exe -m app.acces 42
.\.venv\Scripts\python.exe -m app.acces 24
```

Le terminal affiche le code généré ; seul son dérivé salé est enregistré.
Utiliser `admin@folio.test`, `lecteur42@folio.test` ou `lecteur24@folio.test`.
Ne pas partager le fichier d'accès.

## Structure du projet

| Élément | Rôle |
|---|---|
| [postgresql/](postgresql/) | Scripts PostgreSQL autonomes pour pgAdmin et psql. |
| [mongodb/](mongodb/) | Scripts MongoDB autonomes pour mongosh ou le shell de Compass, avec validateurs et exemples. |
| [app/](app/) | Intégration Python : connexions, lecture, service métier et accès. [interface.py](app/interface.py), les styles, le gabarit et [couvertures/](app/couvertures/) forment l'interface Streamlit. |
| [data/](data/) | Catalogue réel, licence, provenance et outils d'import. Ne pas remplacer le CSV pour nettoyer le projet. |
| [tests/](tests/) | Scénarios SQL, MongoDB et Streamlit ; les cycles d'écriture ciblent les bases de test. |
| [benchmarks/](benchmarks/README.md) | Protocole, plans et résultats de la campagne finale ; les anciennes mesures restent séparées. |
| [docs/](docs/README.md) | Guide étudiant, matrice, soutenance et sources des diagrammes. [docs/archives/](docs/archives/) conserve les anciens rapports et le contrôle historique. |
| [backups/](backups/) | Points de sauvegarde ZIP du **code**, à ne pas confondre avec les sauvegardes de données. |
| [projet.ps1](projet.ps1), [local.py](local.py) | Lanceur Windows et gestion des serveurs locaux ; `setup` ne recharge pas les données. |
| [cycle.py](cycle.py), [reset.py](reset.py) | Cycle PostgreSQL et réinitialisation réservée à `m116_test_pg` ; ne pas utiliser pour préparer une démonstration sur `m116`. |
| [requirements.txt](requirements.txt), [cahier_des_charges.pdf](cahier_des_charges.pdf), [README.md](README.md) | Dépendances de l'application, énoncé du module et point d'entrée. |
| [.env.example](.env.example), [.gitignore](.gitignore), [.streamlit/](.streamlit/), [.vscode/](.vscode/) | Modèle de configuration, exclusions Git, thème Streamlit et raccourci VS Code. |
| `.env`, `.venv/`, `.folio/` | Choix local du moteur, environnement Python, bases, journaux, secrets et sauvegardes de **données**. À conserver sur le poste et à ne pas publier. |

**Dans le module bases de données :** commencer par le [guide étudiant](docs/GUIDE_ETUDIANT.md).
Pour PostgreSQL, étudier [01_creation.sql](postgresql/01_creation.sql),
[02_contraintes.sql](postgresql/02_contraintes.sql),
[13_fonctionnalites.sql](postgresql/13_fonctionnalites.sql) pour le schéma final,
puis [07_requetes.sql](postgresql/07_requetes.sql),
[08_index.sql](postgresql/08_index.sql),
[09_acid.sql](postgresql/09_acid.sql) et [10_concurrence.sql](postgresql/10_concurrence.sql).
Pour MongoDB, étudier [01_creation.js](mongodb/01_creation.js),
[schema.json](mongodb/schema.json), [exemples.json](mongodb/exemples.json),
[03_crud.js](mongodb/03_crud.js), [transactions.js](mongodb/transactions.js),
[07_requetes.js](mongodb/07_requetes.js), [08_agregations.js](mongodb/08_agregations.js)
et [09_index.js](mongodb/09_index.js).
Les deux guides donnent l'ordre complet pour reproduire les opérations en base de test.

## Configuration interne

### Espace lecteur

Après connexion, ouvrez le Catalogue puis **Emprunter**. Folio immobilise un
exemplaire et le compte dans le plafond de trois. L'échéance démarre quand le
bibliothécaire confirme sa remise dans **Prêts et retours**. **Mes emprunts**
affiche l'historique et permet la prolongation si le prêt est éligible.

Pour un titre indisponible, ajoutez-le au panier et confirmez. Une transaction
est faite par titre : les échecs sont affichés et restent dans le panier.
**Mes réservations** indique le rang et permet l'annulation, même après
attribution. **Notifications** affiche les retraits disponibles. On ajoute les
favoris et les avis depuis les fiches ; **Mon profil** liste ses favoris.

Le lecteur est identifié par sa session. Les prêts réutilisent la transaction du comptoir ; les actions du lecteur ne reçoivent pas de numéro d’adhérent saisi. Les cycles PostgreSQL et MongoDB reproduisent les parcours sur leurs bases de test dédiées.

Le lancement crée .env à partir de .env.example. Le réglage FOLIO_MOTEUR=postgres est utilisé par défaut. Pour étudier la deuxième implémentation, arrêter le programme, choisir FOLIO_MOTEUR=mongo dans .env puis relancer. Les deux bases partent des mêmes informations et évoluent indépendamment. Il n’existe aucune synchronisation automatique. L’application ne présente ce choix sur aucune page.

## Reproduction et tests

Depuis PowerShell, remplacer setup dans la commande par l’action voulue. Fermer d’abord le serveur web.

| Action | Effet |
|---|---|
| setup | Ouvre le site sans charger ni réinitialiser de données |
| init-pg | Crée le schéma PostgreSQL et charge le catalogue réel sur une base neuve |
| init-mongo | Crée les collections et charge le catalogue réel uniquement sur une base MongoDB vierge |
| controle | Compare les deux moteurs déjà chargés ; écrit les résultats JSON |
| parcours | Recharge puis teste le parcours Streamlit sur `m116_test_pg` uniquement |
| cycle | Joue les scripts SQL, vérifie les règles et teste l'interface sur `m116_test_pg` uniquement |
| cycle-mongo | Joue les scripts mongosh, vérifie les règles et teste l'interface sur `m116_test_mongo` uniquement |
| integrite-test | Recharge les deux bases de test et compare les données métier sans benchmark |

La [matrice des fonctionnalités](docs/fonctionnalites.md) relie les 23 fonctions
aux vérifications. Ne lancer les migrations sur les bases existantes qu'après accord.

Sous Linux, les mêmes actions sont acceptées par `python local.py`. Voir le [guide PostgreSQL](postgresql/README.md) pour pgAdmin et psql, et le [guide MongoDB](mongodb/README.md) pour mongosh et Compass. Les cycles ne remplacent pas les anciens résultats comparatifs dans [benchmarks](benchmarks/).

Le jeu de titres et sa licence sont décrits dans [SOURCE.md](data/SOURCE.md). Les lecteurs, avis et mouvements sont fictifs. Pour la remise, distinguer les sources DOT actuelles des anciens rendus et rapports signalés dans [README.md](docs/README.md).
