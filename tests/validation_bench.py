"""Validation finale, sans interface et uniquement sur les deux bases de test."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from threading import Barrier
import json
import shutil

from app.db import db, exiger_base_test, exiger_base_test_mongo, pg
from app.lectures import compte
from app.service import operation
from data.mongo import charger_mongo, vider_test_mongo
from reset import recharger_test
from tests.finales import verifier
from tests.integrite import audit
from tests.mongodb import concurrence_application, demonstrations as mongo_demo, verifier_contraintes
from tests.postgresql import demonstrations as pg_demo, migration


def plafond(moteur):
    jour = date(2026, 12, 23)
    lecteur = 51  # Un prêt actif dans le catalogue initial.
    operation(moteur, "emprunter", lecteur, 1, jour)
    assert sum(p[3] is None for p in compte(moteur, lecteur)[2]) == 2
    depart = Barrier(2)

    def demander(copie):
        depart.wait(timeout=10)
        try:
            operation(moteur, "emprunter", lecteur, copie, jour)
            return True
        except ValueError as erreur:
            assert "Limite" in str(erreur), erreur
            return False

    # Deux livres différents : la protection du lecteur doit suffire.
    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(demander, (4, 7))) == 1
    assert sum(p[3] is None for p in compte(moteur, lecteur)[2]) == 3
    print(moteur, ": deux livres concurrents, un seul troisième prêt.", flush=True)


if __name__ == "__main__":
    exiger_base_test_mongo(db)
    with pg() as c:
        exiger_base_test(c)
    shell = shutil.which("mongosh")
    if not shell:
        raise RuntimeError("mongosh est nécessaire aux démonstrations MongoDB.")
    pg_demo()
    migration()
    mongo_demo(shell)
    verifier_contraintes()
    concurrence_application(shell)
    recharger_test()
    vider_test_mongo()
    charger_mongo()
    audit()
    for moteur in ("PostgreSQL", "MongoDB"):
        plafond(moteur)
        verifier(moteur)
    sortie = Path("benchmarks/phase6")
    sortie.mkdir(exist_ok=True)
    resultat = {"bases": ["m116_test_pg", "m116_test_mongo"], "résultat": "réussi",
                "scénarios": ["intégrité et équivalence initiale", "CRUD", "COMMIT et ROLLBACK",
                              "deux prêts sur la même copie", "plafond sur deux livres différents",
                              "FIFO et réattribution", "droits, renouvellement, pénalités et journal"]}
    (sortie / "validation.json").write_text(
        json.dumps(resultat, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
