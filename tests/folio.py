"""Sur le jeu réel vierge uniquement. Les tests modifient les données fictives."""
from datetime import date
from app.lectures import catalogue,stock,fiche,compte,chiffres
from app.service import operation,gestion
from app.db import db, exiger_base_test, exiger_base_test_mongo, pg
from streamlit.testing.v1 import AppTest

def scenario(base):
    if base == "PostgreSQL":
        with pg() as c:
            exiger_base_test(c)
    else:
        exiger_base_test_mongo(db)
    j=date(2026,12,23)
    titres=catalogue(base)
    assert len(titres)==10000 and titres[2001]["titre"]=="Harry Potter: Film Wizardry"
    assert not stock(base).get(2001)
    assert len(fiche(base,2001)[0])==3
    stats=chiffres(base,j)
    assert stats[0]==(5000,2000,5000,0,0)
    for lecteur in [42,43]: operation(base,"reserver",lecteur,2001,j)
    assert compte(base,42)[1]==[(2001,None)]
    operation(base,"retour",1,6001,j)
    assert compte(base,42)[1]==[(2001,6001)]
    assert compte(base,43)[1]==[(2001,None)]
    operation(base,"emprunter",42,6001,j)
    assert compte(base,42)[1]==[]
    operation(base,"retour",24,6024,j)
    assert compte(base,24)[3]==20
    gestion(base,"payer",24)
    assert compte(base,24)[3]==0
    print(base,"catalogue, statistiques, FIFO, retrait et paiement validés")
    return stats

if __name__=="__main__":
    if __import__("sys").argv[-1]!="ui": assert scenario("PostgreSQL")==scenario("MongoDB")
