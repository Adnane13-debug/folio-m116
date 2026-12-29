import json
from pathlib import Path
from app.db import db,pg
from data.seed import J

sql=Path("postgresql/07_requetes.sql").read_text(encoding="utf8").split(";")[1:7]
groupe={"$group":{"_id":"$bookId","n":{"$sum":1}}}
jointure={"$lookup":{"from":"books","localField":"_id","foreignField":"_id","as":"livre"}}
mois=[{"$group":{"_id":{"$dateToString":{"date":"$start","format":"%Y-%m"}},"n":{"$sum":1}}},{"$sort":{"_id":1}}]
retard={"status":"actif","due":{"$lt":J},
        "$or":[{"collectedAt":{"$exists":False}},{"collectedAt":{"$ne":None}}]}
def historique():
    return list(db.loans.find({"memberId":42},{"copyId":1,"start":1,"due":1,"returned":1}).sort([("start",-1),("_id",-1)]))

def comparer(synthetique=False, destination=Path("benchmarks")):
    auteur, categorie = ("Auteur 1", "Genre 1") if synthetique else ("Suzanne Collins", "Ados")
    requetes = sql.copy()
    if synthetique:
        requetes[0] = requetes[0].replace("'Suzanne Collins'", "'Auteur 1'").replace("'Ados'", "'Genre 1'")
    valeurs=[
        [(b["_id"],b["title"]) for b in db.books.find(dict(authors=auteur,categories=categorie)).sort("_id")],
        [(p["_id"],p["memberId"],p["copyId"],(J-p["due"]).days) for p in db.loans.find(retard).sort([("due",1),("_id",1)])],
        [(p["_id"],p["livre"][0]["title"],p["n"]) for p in db.loans.aggregate([groupe,{"$sort":{"n":-1,"_id":1}},{"$limit":10},jointure])],
        [(p["_id"],p["n"]) for p in db.loans.aggregate(mois)],
        [(p["_id"],p["copyId"],p["start"].date(),p["due"].date(),p["returned"].date() if p["returned"] else None) for p in historique()],
        [(p["_id"],p["n"]) for p in db.loans.aggregate([groupe,jointure,{"$unwind":"$livre"},{"$unwind":"$livre.categories"},{"$group":{"_id":"$livre.categories","n":{"$sum":"$n"}}},{"$sort":{"_id":1}}])]
    ]
    effectifs = {}
    with pg() as c:
        for n,v,q in zip(["catalogue","retards","top","mois","historique","categories"],valeurs,requetes,strict=True):
            resultat=c.execute(q).fetchall()
            assert resultat==v,(n,resultat[:1],v[:1])
            print(n,len(v),"lignes identiques")
            if destination is not None:
                (destination / f"{n}.json").write_text(json.dumps(v,default=str,indent=1),encoding="utf8")
            effectifs[n] = len(v)
        for nom in ["books","copies","members","loans","reviews"]:
            total=c.execute("select count(*) from "+nom).fetchone()[0]
            autre=db[nom].count_documents({}) if nom!="copies" else next(db.books.aggregate([{"$unwind":"$copies"},{"$count":"n"}]))["n"]
            assert total==autre
            print(nom,total)
    return effectifs

if __name__=="__main__": comparer()
