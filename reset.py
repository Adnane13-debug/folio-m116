"""Recharger PostgreSQL uniquement, dans m116_test_pg."""
import argparse

from app.db import exiger_base_test, pg
from data.seed import charger_pg


def recharger_test(avec_index=True):
    with pg() as c, c.transaction():
        exiger_base_test(c)
        c.execute("DROP SCHEMA IF EXISTS biblio CASCADE")
        charger_pg(c, avec_index)


if __name__ == "__main__":
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--sans-index", action="store_true")
    options = analyseur.parse_args()
    recharger_test(not options.sans_index)
