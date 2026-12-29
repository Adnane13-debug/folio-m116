import os
from pathlib import Path
import psycopg
from pymongo import MongoClient

def pg():
    return psycopg.connect(
        dbname=os.getenv("FOLIO_PG_DATABASE", "m116"),
        options="-c search_path=biblio,public",
        autocommit=True,
    )

client=MongoClient(os.getenv("MONGO_HOST","127.0.0.1"),port=int(os.getenv("FOLIO_MONGO_PORT","27017")),replicaSet="rs0",serverSelectionTimeoutMS=10000)
db = client[os.getenv("FOLIO_MONGO_DATABASE", "m116")]


def exiger_base_test_mongo(base):
    if base.name != "m116_test_mongo":
        raise RuntimeError("Cette opération exige la base m116_test_mongo.")

def script(c, nom):
    dossier = Path(__file__).resolve().parent.parent / "postgresql"
    c.execute((dossier / nom).read_text(encoding="utf8"))


def exiger_base_test(c):
    if c.execute("SELECT current_database()").fetchone()[0] != "m116_test_pg":
        raise RuntimeError("Cette opération exige la base m116_test_pg.")
