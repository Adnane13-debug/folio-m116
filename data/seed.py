"""Chaque ligne est produite une seule fois par chargement, dans le même ordre."""
import os
from data.catalogue import tables
from random import Random
from datetime import datetime,timedelta
from app.db import pg, script, exiger_base_test

J=datetime(2026,12,23)

def donnees():
    hasard=Random(116)
    if os.getenv("CATALOGUE","reel")=="reel":
        yield from tables()
    else:
        yield "authors",[(i,f"Auteur {i}") for i in range(1,501)]
        yield "categories",[(i,f"Genre {i}") for i in range(1,21)]
        livres=[]
        for i in range(1,10001):
            base=f"978{ i:09d}"
            cle=-sum(int(v)*(1+2*(k%2)) for k,v in enumerate(base))%10
            livres.append((i,base+str(cle),f"Atlas {i:05d}",(i-1)%20+1,["atlas",f"serie{i%7}"]))
        yield "books",livres
        yield "book_authors",[(i,(i-1)%500+1) for i in range(1,10001)]
    yield "copies",[(i,(i+2)//3,"sorti" if 6001<=i<=11000 else "libre") for i in range(1,30001)]
    yield "members",[(i,f"Lecteur {i}",False) for i in range(1,5001)]
    yield "reviews",[(m,m+k*1000,hasard.randint(1,5)) for m in range(1,5001) for k in range(4)]
    for vague in range(40):
        lot=[]
        for m,x in enumerate(hasard.sample(range(1,30001),5000) if vague<39 else range(6001,11001),1):
            depart=J-timedelta(days=(40-vague)*21 if vague<39 else m%25)
            retour=depart+timedelta(days=hasard.randint(1,14)) if vague<39 else None
            lot.append((vague*5000+m,x,m,depart,depart+timedelta(days=14),retour))
        yield "loans",lot

def charger_pg(c, avec_index=True):
    """Créer et charger le catalogue dans un schéma vierge, sans effacer de données."""
    with c.transaction():
        script(c, "01_creation.sql")
        script(c, "02_contraintes.sql")
        for table, lignes in donnees():
            # Les noms de tables proviennent uniquement de donnees().
            with c.cursor().copy(f"COPY {table} FROM STDIN") as flux:
                for ligne in lignes:
                    flux.write_row(ligne)
        script(c, "13_fonctionnalites.sql")
        for table in ("authors", "categories", "loans"):
            c.execute(
                f"SELECT setval(pg_get_serial_sequence(%s, 'id'), max(id)) FROM {table}",
                (table,),
            )
        if avec_index:
            script(c, "08_index.sql")
        c.execute("ANALYZE")

if __name__=="__main__":
    with pg() as connexion:
        charger_pg(connexion)
