"""Parcours sur un schéma et une base de test uniques, sans modifier le catalogue."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
import psycopg
from app import lectures, service
from app.db import pg


def verifier(base):
    jour = date.today()
    op = lambda action, membre, cible: service.operation(base, action, membre, cible, jour)
    for i in range(1, 7):
        service.gestion(base, "lecteur", i, nom=f"Lecteur {i}")
        service.gestion(base, "livre", 0, i, f"Titre {i}", str(i), "Auteur", "Roman")
        service.gestion(base, "copie", i, i)

    def refus(action, motif):
        try:
            action()
        except (ValueError, psycopg.Error) as erreur:
            assert motif in str(erreur), erreur
        else:
            raise AssertionError(motif)

    for i in (1, 2, 3):
        op("emprunter", 1, i)
    refus(lambda: op("emprunter", 1, 4), "trois")
    service.gestion(base, "suspendre", 2)
    refus(lambda: op("emprunter", 2, 4), "suspendu")
    for membre in (3, 4):
        op("reserver", membre, 1)
    refus(lambda: op("reserver", 3, 1), "présente")
    assert service.position_attente(base, 4, 1) == 2
    service.annuler_attente(base, 3, 1)
    assert service.position_attente(base, 4, 1) == 1
    service.operation(base, "retour", 1, 1, jour + timedelta(days=15))
    refus(lambda: op("emprunter", 1, 4), "impayée")
    assert lectures.compte(base, 4)[1] == [(1, 1)]
    op("emprunter", 4, 1)
    assert not lectures.compte(base, 4)[1]

    def tentative(membre):
        try:
            op("emprunter", membre, 5)
            return True
        except (ValueError, psycopg.Error) as erreur:
            assert "indisponible" in str(erreur)
            return False
    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(tentative, (5, 6))) == 1
    assert lectures.stock(base).get(5, 0) == 0
    print(base, ": parcours validé")


if __name__ == "__main__":
    nom = "essai_" + uuid4().hex
    def connexion():
        return psycopg.connect(dbname="m116_test_pg", options=f"-c search_path={nom}", autocommit=True)
    with pg() as admin:
        from app.db import exiger_base_test
        exiger_base_test(admin)
        try:
            with connexion() as c:
                with c.transaction():
                    for fichier in ("01_creation.sql", "02_contraintes.sql", "13_fonctionnalites.sql"):
                        contenu = (Path("postgresql") / fichier).read_text(encoding="utf8")
                        c.execute(contenu.replace("biblio", nom))
            with patch.object(service,"pg",connexion), patch.object(lectures,"pg",connexion):
                verifier("PostgreSQL")
        finally:
            admin.execute("drop schema if exists " + nom + " cascade")
