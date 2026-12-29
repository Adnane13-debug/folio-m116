"""Vérifier PostgreSQL sur m116_test_pg, sans modifier les benchmarks existants."""
import sys

from reset import recharger_test
from tests.folio import scenario as folio
from tests.parcours import scenario as parcours
from tests.postgresql import demonstrations, migration
from tests.regles import acid, regles
from tests.finales import verifier


if __name__ == "__main__":
    if sys.argv[1:] != ["parcours"]:
        demonstrations()
        migration()
        recharger_test()
        acid()
        regles("PostgreSQL")
        recharger_test()
        folio("PostgreSQL")
        verifier("PostgreSQL")
    recharger_test()
    parcours("postgres")
