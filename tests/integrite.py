from app.db import pg,db
from data.seed import J
from datetime import timedelta
from itertools import chain

def audit():
    with pg() as c:
        # Comparaison de chaque clé et valeur métier, indépendamment de l'ordre physique.
        membres={i:(n,s) for i,n,s in c.execute("select * from members")}
        livres={i:(isbn,t,g,tags,a) for i,isbn,t,g,tags,a in c.execute("""select b.id,b.isbn,b.title,g.name,b.tags,array_agg(a.name order by a.id)
          from books b join categories g on b.category_id=g.id join book_authors ba on ba.book_id=b.id
          join authors a on a.id=ba.author_id group by b.id,g.name""")}
        copies={i:(b,s) for i,b,s in c.execute("select * from copies")}
        assert membres=={m["_id"]:(m["name"],m["suspended"]) for m in db.members.find()}
        assert not any(s for n,s in membres.values())
        for b in db.books.find():
            assert livres.pop(b["_id"])==(b["isbn"],b["title"],b["categories"][0],b["tags"],b["authors"])
            assert not b["queue"]
            for v in b["copies"]: assert copies[v["id"]]==(b["_id"],v["status"])
        assert not livres
        assert set(c.execute("select member_id,book_id,rating,comment from reviews"))=={
            (r["memberId"],r["bookId"],r["rating"],r.get("comment","")) for r in db.reviews.find()}
        assert c.execute("select count(*) from favorites").fetchone()[0]==0
        assert db.members.count_documents({"favorites.0":{"$exists":True}})==0
        assert c.execute("select count(*) from reservations").fetchone()[0]==c.execute("select count(*) from penalties").fetchone()[0]==0
        copies_mongo = [v["id"] for b in db.books.find({}, {"copies.id": 1}) for v in b["copies"]]
        assert len(copies_mongo) == len(copies) and set(copies_mongo) == set(copies)
        precedent={}
        lecteurs={}
        flux=db.loans.find().sort("_id",1)
        with c.transaction(), c.cursor(name="controle") as cur:
            cur.execute("select id,copy_id,member_id,start_date,due_date,returned,status,renewed,collected_at from loans order by id")
            for (i,x,m,d,f,r,s,renewed,collected),p in zip(cur,flux,strict=True):
                assert (i,x,m,d,f,r,s,copies[x][0],0,True)==(p["_id"],p["copyId"],p["memberId"],p["start"].date(),p["due"].date(),p["returned"].date() if p["returned"] else None,p["status"],p["bookId"],p["amount"],p["paid"])
                assert d>=precedent.get(x,d) and d>=lecteurs.get(m,d)
                assert f==d+timedelta(days=14) and (r is None or d<=r<=f)
                assert not renewed and not p.get("renewed", False) and collected==p.get("collectedAt",p["start"]).date()==d
                precedent[x]=lecteurs[m]=r or (J.date()+timedelta(days=1))
        assert {x for x,(b,e) in copies.items() if e=="sorti"}=={x for x,r in precedent.items() if r>J.date()}
        print("Intégrité et parité des données initiales validées")
if __name__=="__main__": audit()
