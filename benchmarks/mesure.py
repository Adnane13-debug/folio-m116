"""Comparaison reproductible, exclusivement sur les deux bases de test."""
import csv
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import platform
from statistics import median, stdev
import subprocess
from time import perf_counter_ns

import psycopg
import pymongo
from pymongo.write_concern import WriteConcern

from app.db import db, exiger_base_test, exiger_base_test_mongo, pg, script
from data.mongo import charger_mongo, indexer, vider_test_mongo
from reset import recharger_test
from tests.integrite import audit
from tests.parite import comparer, mois, retard

SORTIE = Path("benchmarks/phase6")
ECHAUFFEMENTS = 2
REPETITIONS = 10
TAILLE_LOT = 1000
DURABILITE = WriteConcern(w="majority", j=True)
DEPART = datetime(2020, 1, 1)
COLONNES_HISTORIQUE = {"copyId": 1, "start": 1, "due": 1, "returned": 1}


def sauver(dossier, nom, valeur):
    (dossier / (nom + ".json")).write_text(
        json.dumps(valeur, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf8"
    )


def materiel():
    informations = {"système": platform.platform(), "processeur": platform.processor(),
                    "processeurs_logiques": os.cpu_count()}
    if os.name == "nt":
        commande = (
            "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);"
            "$cpu=Get-CimInstance Win32_Processor | Select-Object -First 1;"
            "$pc=Get-CimInstance Win32_ComputerSystem;"
            "@{cpu=$cpu.Name; coeurs=$cpu.NumberOfCores; memoire_octets=$pc.TotalPhysicalMemory;"
            "alimentation=(powercfg /getactivescheme | Out-String).Trim()}|ConvertTo-Json -Compress"
        )
        try:
            sortie = subprocess.run(["powershell", "-NoProfile", "-Command", commande],
                                    check=True, capture_output=True, timeout=15, encoding="utf8")
            informations.update(json.loads(sortie.stdout))
        except (OSError, subprocess.SubprocessError, ValueError) as erreur:
            informations["inventaire_windows"] = type(erreur).__name__
    elif Path("/proc/meminfo").exists():
        informations["mémoire"] = Path("/proc/meminfo").read_text().splitlines()[0]
        informations["cpu"] = next(
            (ligne.split(":", 1)[1].strip() for ligne in Path("/proc/cpuinfo").read_text().splitlines()
             if ligne.startswith("model name")), platform.processor()
        )
    return informations


def environnement(c):
    serveur = db.client.admin.command("serverStatus")
    postgres = dict(c.execute("""SELECT name, current_setting(name) FROM pg_settings
            WHERE name IN ('shared_buffers','work_mem','fsync','synchronous_commit','full_page_writes',
                           'max_parallel_workers_per_gather','TimeZone')"""))
    assert postgres["fsync"] == "on" and postgres["synchronous_commit"] == "on", postgres
    return {"machine": materiel(), "instant_utc": datetime.now(timezone.utc).isoformat(),
            "python": platform.python_version(), "psycopg": psycopg.__version__, "pymongo": pymongo.version,
            "postgresql": {"version": c.execute("SELECT version()").fetchone()[0], "paramètres": postgres},
            "mongodb": {
                "version": db.client.server_info()["version"],
                "moteur": serveur["storageEngine"]["name"],
                "cache_octets": serveur["wiredTiger"]["cache"]["maximum bytes configured"],
                "replica_set": db.client.admin.command("hello")["setName"],
                "membres": len(db.client.admin.command("hello")["hosts"]),
                "write_concern_insertion": DURABILITE.document,
            },
            "transport": "TCP boucle locale, pilote Python, sans interface",
            "échauffements": ECHAUFFEMENTS, "répétitions": REPETITIONS, "lot": TAILLE_LOT}


def requetes(prefixe):
    """SQL et commandes MongoDB : même filtre, projection et tri utiles."""
    return {
        "recherche": (
            "SELECT id, title FROM books WHERE title LIKE %s", (prefixe + "%",),
            {"find": "books", "filter": {"title": {"$regex": "^" + prefixe}},
             "projection": {"title": 1}},
        ),
        "historique": (
            """SELECT id, copy_id, start_date, due_date, returned FROM loans
               WHERE member_id = %s ORDER BY start_date DESC, id DESC""", (42,),
            {"find": "loans", "filter": {"memberId": 42}, "projection": COLONNES_HISTORIQUE,
             "sort": {"start": -1, "_id": -1}},
        ),
        "mois": (
            """SELECT to_char(start_date, 'YYYY-MM') AS mois, count(*) FROM loans
               GROUP BY mois ORDER BY mois""", (),
            {"aggregate": "loans", "pipeline": mois, "cursor": {}},
        ),
        "retards": (
            """SELECT id, member_id, copy_id, due_date FROM loans
               WHERE status = 'actif' AND collected_at IS NOT NULL AND due_date < DATE '2026-12-23'
               ORDER BY due_date, id""", (),
            {"find": "loans", "filter": retard, "projection": {"memberId": 1, "copyId": 1, "due": 1},
             "sort": {"due": 1, "_id": 1}},
        ),
    }


def lecture_mongo(commande):
    if "find" in commande:
        return list(db[commande["find"]].find(
            commande["filter"], commande["projection"], sort=list(commande.get("sort", {}).items()) or None
        ))
    return list(db[commande["aggregate"]].aggregate(commande["pipeline"]))


def date_seule(valeur):
    return valeur.date() if valeur is not None else None


def verifier_lectures(c, reqs):
    normalisations = {
        "recherche": lambda d: (d["_id"], d["title"]),
        "historique": lambda d: (d["_id"], d["copyId"], date_seule(d["start"]),
                                  date_seule(d["due"]), date_seule(d["returned"])),
        "mois": lambda d: (d["_id"], d["n"]),
        "retards": lambda d: (d["_id"], d["memberId"], d["copyId"], date_seule(d["due"])),
    }
    effectifs = {}
    for nom, (texte, args, commande) in reqs.items():
        a = c.execute(texte, args).fetchall()
        b = list(map(normalisations[nom], lecture_mongo(commande)))
        assert a and (sorted(a) == sorted(b) if nom == "recherche" else a == b), nom
        effectifs[nom] = len(a)
    return effectifs


def index_existants(c):
    pg_index = c.execute("""SELECT t.relname, x.relname, i.indisunique, i.indisprimary,
               pg_relation_size(x.oid), pg_get_indexdef(x.oid)
        FROM pg_index i JOIN pg_class x ON x.oid = i.indexrelid
        JOIN pg_class t ON t.oid = i.indrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        WHERE n.nspname = 'biblio' ORDER BY t.relname, x.relname""").fetchall()
    mongo_index = {}
    for nom in sorted(db.list_collection_names()):
        taille = db.command("collStats", nom)["indexSizes"]
        mongo_index[nom] = [{**i, "octets": taille[i["name"]]} for i in db[nom].list_indexes()]
    return {"PostgreSQL": [
        dict(table=t, nom=n, unique=u, primaire=p, octets=o, définition=d) for t,n,u,p,o,d in pg_index
    ], "MongoDB": mongo_index}


def integrite_index(index):
    return {
        "PostgreSQL": {i["nom"]: i["définition"] for i in index["PostgreSQL"] if i["unique"]},
        "MongoDB": {f"{t}.{i['name']}": {k: v for k,v in i.items() if k != "octets"}
                    for t, indices in index["MongoDB"].items() for i in indices
                    if i.get("unique") or i["name"] == "_id_"},
    }


def noeuds(plan, cle, descendants):
    return [plan[cle]] + [n for p in plan.get(descendants, []) for n in noeuds(p, cle, descendants)]


def etapes_mongo(valeur):
    if isinstance(valeur, dict):
        noms = [valeur["stage"]] if "stage" in valeur else []
        return noms + [nom for sous in valeur.values() for nom in etapes_mongo(sous)]
    if isinstance(valeur, list):
        return [nom for sous in valeur for nom in etapes_mongo(sous)]
    return []


def resumer_plan(avant, reel, mongo):
    # Pour certaines agrégations, MongoDB expose les statistiques du curseur seul.
    curseur = next((e["$cursor"] for e in mongo.get("stages", []) if "$cursor" in e), None)
    source = curseur if curseur is not None else mongo
    mesures = source.get("executionStats", {})
    return {
        "pg_noeuds": " / ".join(noeuds(reel["Plan"], "Node Type", "Plans")),
        "pg_lignes_estimées": avant["Plan"]["Plan Rows"],
        "pg_lignes_réelles": reel["Plan"]["Actual Rows"],
        "pg_plan_ms": reel["Planning Time"],
        "pg_exécution_ms": reel["Execution Time"],
        "mongo_étapes": " / ".join(dict.fromkeys(etapes_mongo(source["queryPlanner"]["winningPlan"]))),
        "mongo_documents": mesures.get("totalDocsExamined"),
        "mongo_clés": mesures.get("totalKeysExamined"),
        "mongo_résultats": mesures.get("nReturned"),
        "mongo_exécution_ms": mesures.get("executionTimeMillis"),
        "mongo_périmètre": "curseur seulement" if curseur is not None else "requête",
    }


def plans(c, dossier, phase, reqs):
    resultats = []
    for nom, (texte, args, commande) in reqs.items():
        avant = c.execute("EXPLAIN (FORMAT JSON) " + texte, args).fetchone()[0][0]
        reel = c.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + texte, args).fetchone()[0][0]
        mongo = db.command("explain", commande, verbosity="executionStats")
        sauver(dossier, f"plan_{phase}_{nom}", {"pg_estimé": avant, "pg_réel": reel, "mongo": mongo})
        resultats.append({"phase": phase, "opération": nom, **resumer_plan(avant, reel, mongo)})
    return resultats


def insertions(c):
    due, retour = DEPART + timedelta(days=14), DEPART + timedelta(days=7)
    lignes = [(-i, i, i, DEPART, due, retour, DEPART) for i in range(1, TAILLE_LOT + 1)]
    documents = [
        {"_id": identifiant, "copyId": copie, "memberId": lecteur, "bookId": (copie + 2) // 3,
         "start": debut, "due": fin, "returned": rendu, "collectedAt": collecte,
         "renewed": False, "amount": 0, "paid": True, "status": "clos"}
        for identifiant, copie, lecteur, debut, fin, rendu, collecte in lignes
    ]

    def pg_inserer():
        with c.transaction():
            with c.cursor().copy("""COPY loans
                (id, copy_id, member_id, start_date, due_date, returned, collected_at) FROM STDIN""") as flux:
                for ligne in lignes:
                    flux.write_row(ligne)

    def mongo_inserer():
        with db.client.start_session() as session, session.start_transaction(write_concern=DURABILITE):
            db.loans.insert_many(documents, session=session)

    def pg_nettoyer():
        assert c.execute("DELETE FROM loans WHERE id BETWEEN %s AND -1", (-TAILLE_LOT,)).rowcount == TAILLE_LOT

    def mongo_nettoyer():
        assert db.loans.with_options(write_concern=DURABILITE).delete_many(
            {"_id": {"$gte": -TAILLE_LOT, "$lte": -1}}
        ).deleted_count == TAILLE_LOT

    # Vérifier le lot validé dans les deux moteurs avant de chronométrer.
    pg_inserer()
    mongo_inserer()
    try:
        lignes_pg = c.execute("""SELECT id, copy_id, member_id, start_date, due_date, returned, collected_at,
                                        status, renewed FROM loans WHERE id BETWEEN %s AND -1 ORDER BY id""",
                              (-TAILLE_LOT,)).fetchall()
        lignes_mongo = [
            (p["_id"], p["copyId"], p["memberId"], p["start"].date(), p["due"].date(),
             p["returned"].date(), p["collectedAt"].date(), p["status"], p["renewed"])
            for p in db.loans.find({"_id": {"$gte": -TAILLE_LOT, "$lte": -1}}).sort("_id")
        ]
        assert len(lignes_pg) == TAILLE_LOT and lignes_pg == lignes_mongo
    finally:
        pg_nettoyer()
        mongo_nettoyer()

    return {"PostgreSQL": (pg_inserer, pg_nettoyer), "MongoDB": (mongo_inserer, mongo_nettoyer)}


def chrono(c, phase, reqs):
    operations = {"insertion": insertions(c)}
    for nom in ("recherche", "historique", "mois"):
        texte, args, commande = reqs[nom]
        operations[nom] = {
            "PostgreSQL": (lambda q=texte, p=args: c.execute(q, p).fetchall(), None),
            "MongoDB": (lambda q=commande: lecture_mongo(q), None),
        }
    mesures = []
    for nom, moteurs in operations.items():
        for tour in range(1 - ECHAUFFEMENTS, REPETITIONS + 1):
            ordre = ("PostgreSQL", "MongoDB") if tour % 2 else ("MongoDB", "PostgreSQL")
            for moteur in ordre:
                action, nettoyer = moteurs[moteur]
                debut = perf_counter_ns()
                action()
                duree = (perf_counter_ns() - debut) / 1_000_000
                if nettoyer is not None:
                    nettoyer()
                mesures.append({"phase": phase, "opération": nom, "moteur": moteur,
                                "tour": tour, "échauffement": tour <= 0, "ms": round(duree, 6)})
    return mesures


def resume(mesures):
    lignes = []
    for phase, nom, moteur in dict.fromkeys(
        (m["phase"], m["opération"], m["moteur"]) for m in mesures
    ):
        temps = [m["ms"] for m in mesures if (m["phase"], m["opération"], m["moteur"]) ==
                 (phase, nom, moteur) and not m["échauffement"]]
        assert len(temps) == REPETITIONS
        lignes.append({"phase": phase, "opération": nom, "moteur": moteur, "n": len(temps),
                       "médiane_ms": round(median(temps), 3), "min_ms": round(min(temps), 3),
                       "max_ms": round(max(temps), 3), "étendue_ms": round(max(temps)-min(temps), 3),
                       "écart_type_ms": round(stdev(temps), 3)})
    return lignes


def csv_ecrire(dossier, nom, lignes):
    with (dossier / (nom + ".csv")).open("w", newline="", encoding="utf8") as fichier:
        auteur = csv.DictWriter(fichier, fieldnames=list(lignes[0]))
        auteur.writeheader()
        auteur.writerows(lignes)


def mesurer(c, jeu, prefixe):
    dossier = SORTIE / jeu
    dossier.mkdir(exist_ok=True)
    reqs = requetes(prefixe)
    sauver(dossier, "requêtes", reqs)
    os.environ["CATALOGUE"] = jeu
    mesures, synthese_plans = [], []
    for phase in ("avant", "après"):
        print(f"{jeu} — {phase} : chargement et vérification", flush=True)
        recharger_test(avec_index=False)
        vider_test_mongo()
        charger_mongo(avec_index=False)
        # Cet index aide la suppression des livres, mais n'est pas une contrainte.
        c.execute("DROP INDEX favorites_livre")
        index_base = index_existants(c)
        if phase == "après":
            with c.transaction():
                script(c, "08_index.sql")
                c.execute("CREATE INDEX favorites_livre ON favorites(book_id)")
            indexer()
        index = index_existants(c)
        assert integrite_index(index) == integrite_index(index_base)
        sauver(dossier, f"index_{phase}", index)
        c.execute("ANALYZE")
        audit()
        lignes = comparer(synthetique=jeu == "synthetique", destination=None)
        assert all(lignes.values())
        lectures = verifier_lectures(c, reqs)
        volumes = {n: c.execute("SELECT count(*) FROM " + n).fetchone()[0]
                   for n in ("books","copies","members","loans","reviews","reservations","penalties","favorites")}
        assert list(volumes.values())[:5] == [10000, 30000, 5000, 200000, 20000]
        sauver(dossier, f"parité_{phase}", {"volumes_logiques": volumes, "résultats_mesurés": lectures,
                                         "requêtes_métier": lignes})
        synthese_plans.extend(plans(c, dossier, phase, reqs))
        mesures.extend(chrono(c, phase, reqs))
        assert c.execute("SELECT count(*) FROM loans").fetchone() == (volumes["loans"],)
        assert db.loans.count_documents({}) == volumes["loans"]
        print(f"{jeu} — {phase} : plans, {4 * 2 * REPETITIONS} mesures et nettoyage vérifiés", flush=True)
    csv_ecrire(dossier, "brut", mesures)
    csv_ecrire(dossier, "resume", resume(mesures))
    csv_ecrire(dossier, "plans", synthese_plans)


if __name__ == "__main__":
    exiger_base_test_mongo(db)
    with pg() as c:
        exiger_base_test(c)
        SORTIE.mkdir(exist_ok=True)
        c.execute("SET TIME ZONE 'UTC'")
        c.execute("SET synchronous_commit = on")
        sauver(SORTIE, "environnement", environnement(c))
        mesurer(c, "synthetique", "Atlas 00")
        mesurer(c, "reel", "Harry Potter")
