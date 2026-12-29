"""Joue les scripts SQL pédagogiques sur m116_test_pg, sans MongoDB."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import sleep

from psycopg import errors

from app.db import exiger_base_test, pg, script


def lire(nom):
    return (Path("postgresql") / nom).read_text(encoding="utf8")


def demonstrations():
    with pg() as a, pg() as b:
        exiger_base_test(a)
        exiger_base_test(b)
        with a.transaction():
            a.execute("DROP SCHEMA IF EXISTS biblio CASCADE")
            script(a, "01_creation.sql")
            script(a, "02_contraintes.sql")
        script(a, "03_insertion.sql")
        avant = a.execute("SELECT id, start_date, returned FROM loans ORDER BY id").fetchall()
        with a.transaction():
            # L'ancienne base Folio, conservée pendant les phases 2 et 3,
            # peut encore avoir le CHECK sans nom explicite.
            a.execute("""ALTER TABLE loans DROP CONSTRAINT loans_dates,
                         ADD CHECK (due_date = start_date + 14 AND returned >= start_date)""")
            script(a, "13_fonctionnalites.sql")
        assert a.execute("SELECT id, collected_at, returned FROM loans ORDER BY id").fetchall() == avant
        assert a.execute("SELECT count(*) FROM loans WHERE renewed").fetchone() == (0,)
        print("Migration phase 4 : identifiants, dates et historique conservés.")
        script(a, "04_emprunt.sql")
        assert a.execute("SELECT status FROM copies WHERE id = 101").fetchone() == ("sorti",)
        assert a.execute("SELECT count(*) FROM loans WHERE copy_id = 101 AND returned IS NULL").fetchone() == (1,)
        script(a, "05_retour.sql")
        assert a.execute("SELECT status FROM copies WHERE id = 101").fetchone() == ("libre",)
        assert a.execute("SELECT status FROM loans WHERE copy_id = 101").fetchone() == ("clos",)
        script(a, "06_reservation.sql")
        assert a.execute("SELECT member_id, copy_id FROM reservations WHERE book_id = 201").fetchone() == (102, None)
        try:
            a.execute("UPDATE reservations SET copy_id = 101 WHERE book_id = 201")
        except errors.ForeignKeyViolation as erreur:
            assert erreur.diag.constraint_name == "reservations_copie_livre_fk"
        else:
            raise AssertionError("Une réservation a accepté la copie d'un autre livre")

        essai, verification = lire("09_acid.sql").split("\nROLLBACK;", 1)
        try:
            a.execute(essai)
        except errors.UniqueViolation as erreur:
            assert erreur.diag.constraint_name == "actif_unique"
        else:
            raise AssertionError("Le deuxième prêt actif aurait dû échouer")
        a.execute("ROLLBACK;" + verification)
        assert a.execute("SELECT status FROM copies WHERE id = 101").fetchone() == ("libre",)
        assert a.execute("SELECT status FROM loans WHERE copy_id = 101").fetchall() == [("clos",)]
        print("SQL : prêt, retour, réservation, clé étrangère et rollback validés.")

        concurrence = lire("10_concurrence.sql")
        bloc_a, suite = concurrence.split("-- B1", 1)
        bloc_b, suite = ("-- B1" + suite).split("-- A2", 1)
        validation, fin = ("-- A2" + suite).split("-- B2", 1)
        a.execute(bloc_a)
        with ThreadPoolExecutor(1) as pool:
            futur = pool.submit(b.execute, bloc_b)
            bloque = False
            try:
                for _ in range(100):
                    bloque, = a.execute(
                        "SELECT pg_backend_pid() = ANY(pg_blocking_pids(%s))",
                        (b.info.backend_pid,),
                    ).fetchone()
                    if bloque:
                        break
                    sleep(.02)
            finally:
                a.execute(validation)
            assert bloque, "Aucun verrou détecté dans la session B"
            resultats = futur.result(timeout=5)
            while resultats.nextset():
                pass
            assert resultats.rowcount == 0
        b.execute("-- B2" + fin)
        assert a.execute("SELECT member_id FROM loans WHERE copy_id = 301 AND returned IS NULL").fetchall() == [(101,)]
        with a.transaction():
            script(a, "08_index.sql")
        script(a, "07_requetes.sql")
        script(a, "11_plans.sql")
        print("SQL : attente de B observée, un seul prêt actif ; requêtes et plans exécutés.")


def migration():
    """Reproduit les anciennes contraintes sur le petit jeu, puis migre."""
    with pg() as c:
        exiger_base_test(c)
        with c.transaction():
            c.execute("""
                ALTER TABLE reservations DROP CONSTRAINT reservations_copie_livre_fk;
                ALTER TABLE reservations ADD FOREIGN KEY (copy_id) REFERENCES copies;
                ALTER TABLE copies DROP CONSTRAINT copies_id_livre_unique;
                ALTER TABLE authors ALTER COLUMN id DROP IDENTITY;
                ALTER TABLE categories ALTER COLUMN id DROP IDENTITY;
                UPDATE reservations SET copy_id = 101 WHERE book_id = 201;
            """)
        try:
            script(c, "12_migration.sql")
        except errors.ForeignKeyViolation:
            c.execute("ROLLBACK")
        else:
            raise AssertionError("La migration a accepté une ancienne réservation incohérente")
        assert c.execute("SELECT copy_id FROM reservations WHERE book_id = 201").fetchone() == (101,)

        c.execute("UPDATE reservations SET copy_id = NULL WHERE book_id = 201")
        script(c, "12_migration.sql")
        assert c.execute("SELECT id FROM authors WHERE name = 'Camille Essai'").fetchone() == (1,)
        assert c.execute("SELECT id FROM books ORDER BY id").fetchall() == [(101,), (201,), (301,)]
        assert c.execute("INSERT INTO authors (name) VALUES ('Autre auteur') RETURNING id").fetchone() == (2,)
        assert c.execute("INSERT INTO categories (name) VALUES ('Autre catégorie') RETURNING id").fetchone() == (2,)
        print("Migration : données et ID conservés, séquences recalées, échec incohérent sans effet.")
        script(c, "14_fonctionnalites_demo.sql")
        assert c.execute("""SELECT p.amount, p.paid FROM penalties p JOIN loans l ON p.loan_id=l.id
                            WHERE l.copy_id=701""").fetchone() == (6, True)
        assert c.execute("SELECT member_id FROM reservations WHERE copy_id=701").fetchone() == (102,)
        print("SQL phase 4 : gestion, retrait, prolongation, favoris, avis, réattribution et journal vérifiés.")
