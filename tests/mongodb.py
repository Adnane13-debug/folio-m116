"""Vérifications MongoDB et interface sur m116_test_mongo uniquement."""
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier

from pymongo.errors import DuplicateKeyError, WriteError

from app.db import db, exiger_base_test_mongo
from app.service import operation
from data.mongo import charger_mongo, creer_collections, vider_test_mongo
from tests.espace_client import verifier as espace_client
from tests.folio import scenario as folio
from tests.parcours import scenario as parcours
from tests.regles import refus, regles
from tests.finales import verifier


def executer_shell(mongosh, code):
    port = os.environ.get("FOLIO_MONGO_PORT", "27017")
    uri = f"mongodb://127.0.0.1:{port}/m116_test_mongo?replicaSet=rs0"
    sortie = subprocess.run(
        [mongosh, uri, "--norc", "--quiet", "--eval", code],
        capture_output=True, encoding="utf8", errors="replace", timeout=60,
    )
    if sortie.returncode:
        raise RuntimeError(sortie.stderr or sortie.stdout)


def jeu_shell(mongosh):
    vider_test_mongo()
    executer_shell(mongosh, """
        load("mongodb/01_creation.js");
        load("mongodb/02_insertion.js");
    """)


def demonstrations(mongosh):
    jeu_shell(mongosh)
    avant = list(db.loans.find().sort("_id", 1))
    # Les documents de 02 sont au format historique (pas de champs de phase 4).
    db.activity_logs.drop()
    executer_shell(mongosh, 'load("mongodb/13_fonctionnalites.js");')
    assert "activity_logs" in db.list_collection_names()
    assert list(db.loans.find().sort("_id", 1)) == avant
    print("Migration phase 4 : documents historiques et identifiants MongoDB inchangés.", flush=True)
    avant_rollback = db.members.find_one({"_id": 101})
    executer_shell(mongosh, 'load("mongodb/11_rollback.js"); load("mongodb/03_crud.js");')
    assert db.books.find_one({"_id": 601})["copies"][0]["status"] == "libre"
    assert db.loans.count_documents({"copyId": 601}) == 0
    assert db.members.find_one({"_id": 101}) == avant_rollback
    assert db.books.count_documents({"_id": {"$lt": 0}}) == 0
    assert db.members.count_documents({"_id": {"$lt": 0}}) == 0
    assert db.reviews.count_documents({"bookId": {"$lt": 0}}) == 0

    executer_shell(mongosh, 'load("mongodb/04_emprunt.js");')
    assert db.loans.count_documents({"copyId": 101, "status": "actif"}) == 1
    assert db.books.find_one({"_id": 101})["copies"][0]["status"] == "sorti"
    executer_shell(mongosh, 'load("mongodb/06_reservation.js"); load("mongodb/05_retour.js");')
    assert db.books.find_one({"_id": 101})["copies"][0]["status"] == "libre"
    assert db.books.find_one({"_id": 201})["queue"] == [
        {"memberId": 101, "copyId": 201}, {"memberId": 102, "copyId": None}
    ]
    assert db.loans.find_one({"copyId": 201})["amount"] == 6
    assert not db.loans.find_one({"copyId": 201})["paid"]
    print("mongosh : commit, rollback, CRUD, prêt, retour et FIFO validés.", flush=True)

    executer_shell(mongosh, """
        load("mongodb/10_concurrence.js");
        function refusAttendu(lecteur, copie, motif, code) {
            try { tenterFolio(lecteur, copie); }
            catch (e) {
                if (e.code === code || (motif && String(e).includes(motif))) return;
                throw e;
            }
            throw Error("La seconde tentative aurait dû échouer.");
        }
        commencerFolio(101, 301);
        refusAttendu(102, 301, "", 112);
        finirFolio();
        refusAttendu(102, 301, "Exemplaire indisponible", -1);
        commencerFolio(105, 401);
        refusAttendu(105, 402, "", 112);
        finirFolio();
        refusAttendu(105, 402, "Limite de trois prêts", -1);
        load("mongodb/07_requetes.js");
        load("mongodb/08_agregations.js");
        load("mongodb/12_plans.js");
        load("mongodb/09_index.js");
        load("mongodb/12_plans.js");
    """)
    assert db.loans.count_documents({"copyId": 301, "status": "actif"}) == 1
    assert db.loans.count_documents({"memberId": 105, "status": "actif"}) == 3
    assert db.books.find_one({"_id": 402})["copies"][0]["status"] == "libre"
    print("mongosh : deux conflits observés ; relecture, requêtes, agrégations et plans validés.", flush=True)
    executer_shell(mongosh, """
        try { load("mongodb/14_fonctionnalites_demo.js"); }
        catch (erreur) { console.error(erreur.stack); throw erreur; }
    """)
    assert db.loans.find_one({"copyId": 701})["amount"] == 6
    assert db.loans.find_one({"copyId": 701})["paid"]
    assert db.books.find_one({"_id": 701})["queue"] == [{"memberId": 102, "copyId": 701}]
    print("mongosh phase 4 : gestion, retrait, prolongation, réattribution et journal vérifiés.", flush=True)


def verifier_contraintes():
    pret = db.loans.find_one({"copyId": 202}, {"_id": 0})
    livre = db.books.find_one({"_id": 201})
    essais = [
        (lambda: db.loans.insert_one(pret.copy()), DuplicateKeyError),
        (lambda: db.loans.insert_one(dict(pret, copyId=999, due=pret["start"])), WriteError),
        (lambda: db.books.insert_one(dict(livre, _id=999, copies=[])), DuplicateKeyError),
        (lambda: db.books.insert_one(dict(livre, _id=999, isbn="NOUVEAU")), DuplicateKeyError),
        (lambda: db.reviews.insert_one({"memberId": 103, "bookId": 201, "rating": 4}), DuplicateKeyError),
        (lambda: db.reviews.insert_one({"memberId": 102, "bookId": 201, "rating": 0}), WriteError),
    ]
    for ecrire, erreur in essais:
        try:
            ecrire()
        except erreur:
            continue
        raise AssertionError("Une écriture invalide a été acceptée.")
    print("MongoDB : validateurs et quatre index d'unicité vérifiés.", flush=True)


def concurrence_application(mongosh):
    jeu_shell(mongosh)
    jour = datetime(2026, 12, 1).date()

    def deux_prets(premier, second, motif):
        depart = Barrier(2)

        def tenter(lecteur_copie):
            lecteur, copie = lecteur_copie
            depart.wait(timeout=5)
            try:
                operation("MongoDB", "emprunter", lecteur, copie, jour)
                return True
            except ValueError as erreur:
                assert motif in str(erreur), erreur
                return False

        with ThreadPoolExecutor(2) as fils:
            assert sum(fils.map(tenter, (premier, second))) == 1

    deux_prets((101, 301), (102, 301), "indisponible")
    deux_prets((105, 401), (105, 402), "Limite")
    assert db.loans.count_documents({"copyId": 301, "status": "actif"}) == 1
    assert db.loans.count_documents({"memberId": 105, "status": "actif"}) == 3
    print("Python : deux appels concurrents, un seul gagnant dans chaque scénario.", flush=True)


def jeu_reel():
    vider_test_mongo()
    charger_mongo()


if __name__ == "__main__":
    exiger_base_test_mongo(db)
    refus(lambda: vider_test_mongo(db.client["m116"]), "m116_test_mongo")
    mongosh = shutil.which("mongosh")
    if mongosh:
        demonstrations(mongosh)
        verifier_contraintes()
        concurrence_application(mongosh)
    else:
        print("mongosh absent : démonstrations shell et concurrence dédiée non exécutées.", flush=True)
    vider_test_mongo()
    creer_collections(db)
    espace_client("MongoDB")
    refus(lambda: charger_mongo(), "pas vierge")
    jeu_reel()
    regles("MongoDB")
    jeu_reel()
    folio("MongoDB")
    verifier("MongoDB")
    jeu_reel()
    parcours("mongo")
