# Deux sessions PostgreSQL

Exécuter [le scénario de concurrence](../postgresql/10_concurrence.sql)
sur `m116_test_pg` en suivant [le guide PostgreSQL](../postgresql/README.md).
Ne pas jouer ce scénario sur le catalogue Folio existant.

Sous `READ COMMITTED`, chaque instruction relit les données validées.
B attend le verrou pris par A sur le livre. Après le commit de A, B voit
l'exemplaire sorti et insère zéro ligne. L'index unique partiel interdit
aussi le double prêt actif à un client qui contournerait le service.
Le test automatique utilise `pg_blocking_pids` pour vérifier l'attente.
