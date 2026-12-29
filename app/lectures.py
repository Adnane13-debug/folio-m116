"""Les deux moteurs renvoient les mêmes champs à l'interface."""
from app.db import pg,db
from data.catalogue import lire,CHEMIN
from datetime import datetime,time
import re

def catalogue(moteur):
    if moteur=="PostgreSQL":
        with pg() as c:
            lignes=c.execute("""select b.id,b.title,b.isbn,g.name,string_agg(a.name,', ' order by a.id),b.tags
            from books b join categories g on b.category_id=g.id join book_authors l on l.book_id=b.id
            join authors a on a.id=l.author_id group by b.id,g.name order by b.id""").fetchall()
    else:
        lignes=[(b["_id"],b["title"],b["isbn"],b["categories"][0],", ".join(b["authors"]),b["tags"]) for b in db.books.find({},{"copies":0,"queue":0}).sort("_id")]
    infos={int(v["id"]):v for v in lire(CHEMIN)}
    livres={}
    for i,t,code,g,a,tags in lignes:
        info=infos.get(i,{})
        if info.get("titre")!=t and info.get("code")!=code: info={}
        livres[i]=dict(id=i,titre=t,code=code,genre=g,auteur=a,famille=tags[0] if tags else "Nouveautés",image=info.get("image",""),annee=info.get("annee",""))
    return livres

def stock(moteur):
    if moteur=="PostgreSQL":
        with pg() as c:
            return dict(c.execute("select book_id,count(*) from copies where status='libre' group by book_id").fetchall())
    return {b["_id"]:sum(v["status"]=="libre" for v in b["copies"]) for b in db.books.find({},{"copies.status":1})}

def fiche(moteur,x):
    if moteur=="PostgreSQL":
        with pg() as c:
            copies=c.execute("select id,status from copies where book_id=%s order by id",(x,)).fetchall()
            notes=[r[0] for r in c.execute("select rating from reviews where book_id=%s",(x,))]
    else:
        copies=[(v["id"],v["status"]) for v in db.books.find_one({"_id":x})["copies"]]
        notes=[r["rating"] for r in db.reviews.find({"bookId":x})]
    return copies,notes

def compte(moteur,m):
    if moteur=="PostgreSQL":
        with pg() as c:
            identite=c.execute("select name,suspended from members where id=%s",(m,)).fetchone()
            file=c.execute("select book_id,copy_id from reservations where member_id=%s order by id",(m,)).fetchall()
            prets=c.execute("""select c.book_id,copy_id,due_date,returned,coalesce(p.amount,0),coalesce(p.paid,true)
                from loans l join copies c on c.id=l.copy_id left join penalties p on p.loan_id=l.id where member_id=%s order by start_date desc,l.id desc""",(m,)).fetchall()
    else:
        r=db.members.find_one({"_id":m})
        identite=(r["name"],r["suspended"]) if r else None
        file=[(b["_id"],v["copyId"]) for b in db.books.find({"queue.memberId":m}) for v in b["queue"] if v["memberId"]==m]
        prets=[(p["bookId"],p["copyId"],p["due"].date(),p["returned"].date() if p["returned"] else None,p["amount"],p["paid"]) for p in db.loans.find({"memberId":m}).sort([("start",-1),("_id",-1)])]
    if not identite: raise ValueError("Ce numéro d’adhérent est inconnu.")
    return identite,file,prets,sum(p[4] for p in prets if not p[5])

def chiffres(moteur,j):
    if moteur=="PostgreSQL":
        with pg() as c:
            n=c.execute("""select count(*) filter(where returned is null),count(*) filter(where returned is null and collected_at is not null and due_date<%s),
            (select count(*) from members),(select count(*) from reservations),(select coalesce(sum(amount),0) from penalties where not paid) from loans""",(j,)).fetchone()
            mois=c.execute("select to_char(start_date,'YYYY-MM'),count(*) from loans group by 1 order by 1 desc limit 12").fetchall()
            top=c.execute("select book_id,count(*) n from loans join copies on copies.id=copy_id group by book_id order by n desc,book_id limit 5").fetchall()
    else:
        n=(db.loans.count_documents({"status":"actif"}),db.loans.count_documents({
            "status":"actif","due":{"$lt":datetime.combine(j,time())},
            "$or":[{"collectedAt":{"$exists":False}},{"collectedAt":{"$ne":None}}]}),
            db.members.count_documents({}),sum(len(b["queue"]) for b in db.books.find({"queue.0":{"$exists":True}},{"queue":1})),
            sum(p["amount"] for p in db.loans.find({"paid":False})))
        def groupes(cle,ordre,limite):
            return [(v["_id"],v["n"]) for v in db.loans.aggregate([{"$group":{"_id":cle,"n":{"$sum":1}}},{"$sort":ordre},{"$limit":limite}])]
        mois=groupes({"$dateToString":{"date":"$start","format":"%Y-%m"}},{"_id":-1},12)
        top=groupes("$bookId",{"n":-1,"_id":1},5)
    return n,mois,top


def chercher(moteur, texte="", famille=None, genre=None, disponible=None):
    """Les moteurs filtrent ; l'interface reçoit seulement les identifiants."""
    mots = texte.split()[:12]
    if moteur == "PostgreSQL":
        sql = """SELECT b.id FROM books b JOIN categories g ON g.id = b.category_id
            WHERE (%s::text IS NULL OR coalesce(b.tags[1], 'Nouveautés') = %s)
              AND (%s::text IS NULL OR g.name = %s)
              AND (%s::boolean IS NULL OR %s = EXISTS
                   (SELECT 1 FROM copies c WHERE c.book_id = b.id AND c.status = 'libre'))"""
        args = [famille, famille, genre, genre, disponible, disponible]
        for mot in mots:
            sql += """ AND (strpos(lower(concat_ws(' ', b.title, b.isbn, g.name, b.id)), lower(%s)) > 0
                   OR EXISTS (SELECT 1 FROM book_authors ba JOIN authors a ON a.id = ba.author_id
                              WHERE ba.book_id = b.id AND strpos(lower(a.name), lower(%s)) > 0))"""
            args.extend((mot, mot))
        with pg() as c:
            return [i for i, in c.execute(sql + " ORDER BY b.id", args)]

    filtre = {}
    if famille == "Nouveautés":
        filtre["$or"] = [{"tags.0": famille}, {"tags.0": {"$exists": False}}]
    elif famille is not None:
        filtre["tags.0"] = famille
    if genre is not None:
        filtre["categories"] = genre
    if disponible is not None:
        filtre["copies.status"] = "libre" if disponible else {"$ne": "libre"}
    if mots:
        criteres = []
        for mot in mots:
            regex = {"$regex": re.escape(mot), "$options": "i"}
            choix = [{champ: regex} for champ in ("title", "authors", "isbn", "categories")]
            choix.append({"$expr": {"$regexMatch": {"input": {"$toString": "$_id"},
                                                    "regex": re.escape(mot), "options": "i"}}})
            criteres.append({"$or": choix})
        filtre["$and"] = criteres
    return [v["_id"] for v in db.books.find(filtre, {"_id": 1}).sort("_id")]


def favoris(moteur, lecteur):
    if moteur == "PostgreSQL":
        with pg() as c:
            return [i for i, in c.execute(
                "SELECT book_id FROM favorites WHERE member_id = %s ORDER BY book_id", (lecteur,)
            )]
    membre = db.members.find_one({"_id": lecteur}, {"favorites": 1}) or {}
    return sorted(f["bookId"] for f in membre.get("favorites", []))


def avis_textes(moteur, livre):
    if moteur == "PostgreSQL":
        with pg() as c:
            return c.execute("""SELECT rating, comment FROM reviews
                                WHERE book_id = %s AND comment <> '' ORDER BY member_id""", (livre,)).fetchall()
    return [(r["rating"], r["comment"]) for r in db.reviews.find(
        {"bookId": livre, "comment": {"$type": "string", "$ne": ""}}
    ).sort("memberId")]


def details_prets(moteur, lecteur):
    if moteur == "PostgreSQL":
        with pg() as c:
            lignes = c.execute("""SELECT copy_id, due_date, start_date, collected_at, renewed
                                  FROM loans WHERE member_id = %s ORDER BY start_date DESC, id DESC""",
                               (lecteur,)).fetchall()
    else:
        lignes = [(p["copyId"], p["due"].date(), p["start"].date(),
                   p.get("collectedAt", p["start"]).date() if p.get("collectedAt", p["start"]) else None,
                   p.get("renewed", False))
                  for p in db.loans.find({"memberId": lecteur}).sort([("start", -1), ("_id", -1)])]
    return {(x, fin): (debut, retrait, prolonge) for x, fin, debut, retrait, prolonge in reversed(lignes)}


def activites(moteur):
    if moteur == "PostgreSQL":
        with pg() as c:
            return c.execute("""SELECT actor, action, description, created_at FROM activity_logs
                                ORDER BY id DESC LIMIT 50""").fetchall()
    return [(d["actor"], d["action"], d["description"], d["createdAt"])
            for d in db.activity_logs.find().sort([("createdAt", -1), ("_id", -1)]).limit(50)]
