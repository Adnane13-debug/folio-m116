import json
from pathlib import Path
from app.db import db, exiger_base_test_mongo
from data.seed import donnees

def indexer(base=db):
    base.books.create_index("title")
    base.books.create_index("categories")
    base.loans.create_index([("memberId",1),("start",-1),("_id",-1)])
    base.loans.create_index([("status",1),("due",1),("_id",1)])

def creer_collections(base):
    """Installer les validateurs et index d'intégrité sur une base vierge."""
    if base.list_collection_names():
        raise RuntimeError("La base MongoDB n'est pas vierge. Aucun chargement effectué.")
    for nom, schema in json.loads(Path("mongodb/schema.json").read_text(encoding="utf8")).items():
        base.create_collection(nom, validator=schema)
    base.books.create_index("isbn",unique=True)
    base.books.create_index("copies.id",unique=True)
    base.reviews.create_index([("memberId",1),("bookId",1)],unique=True)
    base.loans.create_index("copyId",unique=True,partialFilterExpression={"status":"actif"})


def charger_mongo(base=db, avec_index=True):
    """Charger le catalogue et les données simulées sans effacer de collection."""
    creer_collections(base)
    for t,lot in donnees():
        if t=="authors": auteurs=dict(lot)
        if t=="categories": genres=dict(lot)
        if t=="books":
            livres={i:dict(_id=i,isbn=s,title=n,categories=[genres[g]],authors=[],tags=tags,copies=[],queue=[]) for i,s,n,g,tags in lot}
        if t=="book_authors":
            for i,a in lot: livres[i]["authors"].append(auteurs[a])
        if t=="copies":
            cle={}
            for x,i,e in lot:
                cle[x]=i
                livres[i]["copies"].append(dict(id=x,status=e))
            base.books.insert_many(list(livres.values()))
        if t=="members": base.members.insert_many([dict(_id=i,name=n,suspended=s) for i,n,s in lot])
        if t=="reviews": base.reviews.insert_many([dict(memberId=m,bookId=b,rating=r) for m,b,r in lot])
        if t=="loans":
            base.loans.insert_many([dict(_id=i,copyId=x,memberId=m,bookId=cle[x],start=d,due=f,returned=r,status="clos" if r else "actif",amount=0,paid=True) for i,x,m,d,f,r in lot])
    if avec_index:
        indexer(base)


def vider_test_mongo(base=db):
    exiger_base_test_mongo(base)
    base.client.drop_database(base.name)

if __name__=="__main__":
    charger_mongo()
