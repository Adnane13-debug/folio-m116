# Documentation Folio

- **Référence actuelle :** [guide étudiant](GUIDE_ETUDIANT.md), [matrice des 23 fonctionnalités](fonctionnalites.md) et [conformité au cahier des charges](conformite.md).
- **Pour présenter le projet :** [guide de soutenance](guide_soutenance.md), [scénario de démonstration](demonstration.md) et [exercice de concurrence](concurrence.md). Le fichier [consignes.txt](consignes.txt) est une transcription de travail ; le [cahier des charges PDF](../cahier_des_charges.pdf) fait foi.
- **Diagrammes :** [modèle relationnel](modele.dot), [architecture PostgreSQL](Architecture_PostgreSQL.dot) et [architecture MongoDB](Architecture_MongoDB.dot) sont les sources mises à jour. Les [anciens rendus](archives/diagrammes/) et [captures historiques](archives/captures/) sont archivés. Le générateur des anciens rapports utilise leurs nouveaux chemins.
- **Archives :** [anciens rapports Word/PDF et contrôle local du 23 décembre](archives/). Ils sont conservés comme référence et ne décrivent pas nécessairement la version actuelle.

Le script [rapports.py](rapports.py) génère les rapports à partir des supports
et des anciennes mesures ; ses dépendances sont décrites dans
[requirements.txt](requirements.txt). L'ancien générateur
[architectures.py](archives/architectures.py) est archivé : il contient le
modèle précédent et ne doit pas être lancé, car il écraserait les sources DOT
actuelles. Pour un nouveau rendu, utiliser Graphviz directement sur le DOT
actuel, par exemple `dot -Tpdf docs/Architecture_PostgreSQL.dot -o Architecture_PostgreSQL.pdf`.
