from concurrent.futures import ThreadPoolExecutor
from time import sleep
from datetime import timedelta
import psycopg
from pymongo.errors import WriteError
from app.db import db,pg,exiger_base_test,exiger_base_test_mongo
from app.postgres import emprunter
from app.service import operation,gestion
from data.seed import J
from streamlit.testing.v1 import AppTest

def refus(f,motif):
    try: f()
    except (ValueError,RuntimeError,psycopg.Error,WriteError) as e:
        assert motif in str(e),(motif,str(e))
        print("Refus confirmé",motif)
        return
    raise AssertionError(motif)

def acid():
    with pg() as c,pg() as b,ThreadPoolExecutor(1) as pool:
        exiger_base_test(c)
        exiger_base_test(b)
        def etat(x):
            print(x,c.execute("select status,(select count(*) from loans where copy_id=c.id and returned is null) from copies c where id=%s",(x,)).fetchone())
        def prendre(conn,m,x):
            with conn.transaction():
                return emprunter(conn, m, x, J.date())
        print(c.execute("show transaction_isolation").fetchone())
        etat(4)
        with c.transaction(): prendre(c,10,4)
        etat(4)
        etat(5)
        try:
            with c.transaction():
                prendre(c,11,5)
                etat(5)
                prendre(c,12,5)
        except ValueError as e: print("ROLLBACK", e)
        else: raise AssertionError()
        etat(5)
        assert c.execute("select status from copies where id=5").fetchone()==("libre",)
        etat(6)
        with c.transaction():
            prendre(c,13,6)
            futur=pool.submit(prendre,b,14,6)
            for _ in range(100):
                if c.execute("select pg_backend_pid()=any(pg_blocking_pids(%s))",(b.info.backend_pid,)).fetchone()[0]: break
                sleep(.02)
            else: raise AssertionError("Aucun verrou observé")
            print("Session B bloquée par A")
        refus(futur.result,"indisponible")
        etat(6)
        assert c.execute("select member_id from loans where copy_id=6 and returned is null").fetchall()==[(13,)]

def regles(base):
    if base == "PostgreSQL":
        with pg() as c:
            exiger_base_test(c)
    else:
        exiger_base_test_mongo(db)
    print(base)
    def op(a,m,x,k=0): return operation(base,a,m,x,J.date()+timedelta(days=k))
    def empr(m,x): return op("emprunter",m,x)
    def admin(a,m,x=0,n=5): gestion(base,a,m,x,note=n)
    refus(lambda:empr(90000,1),"inconnu")
    refus(lambda:empr(1,90000),"inconnu")
    refus(lambda:op("reserver",1,90000),"inconnu")
    refus(lambda:op("reserver",1,1),"disponible")
    admin("suspendre",1)
    refus(lambda:empr(1,1),"suspendu")
    admin("réactiver",1)
    assert empr(1,1)=="Échéance 2027-01-06"
    refus(lambda:empr(2,1),"indisponible")
    empr(1,2)
    refus(lambda:empr(1,3),"Limite")
    empr(2,3)
    for m in [3,4]: op("reserver",m,1)
    refus(lambda:op("reserver",3,1),"déjà")
    refus(lambda:op("retour",1,1,-1),"impossible")
    assert op("retour",1,1,17)=="3 jours de retard, 6 MAD"
    refus(lambda:op("retour",1,1,18),"impossible")
    refus(lambda:empr(1,7),"impayée")
    admin("payer",1)
    op("emprunter",1,7,18)
    refus(lambda:op("emprunter",4,1,18),"indisponible")
    op("emprunter",3,1,18)
    op("retour",1,2,14)
    op("emprunter",4,2,19)
    for n in [0,6]: refus(lambda:admin("avis",2,1,n),"check constraint" if base=="PostgreSQL" else "validation")
    admin("avis",2,1,1)
    refus(lambda:admin("avis",2,1),"duplicate key")
    gestion(base,"livre",1,10001,"Essai","test","Auteur","Genre")
    gestion(base,"copie",30001,10001)
    gestion(base,"lecteur",5001,nom="Test")
    empr(5001,30001)
    if base=="PostgreSQL":
        with pg() as c:
            refus(lambda:c.execute("insert into loans(copy_id,member_id,start_date,due_date) values(1,2,current_date,current_date+14)"),"actif_unique")
            refus(lambda:c.execute("insert into loans(copy_id,member_id,start_date,due_date) values(9,2,current_date,current_date)"),"check constraint")
    else:
        p=db.loans.find_one(dict(copyId=1,status="actif"))
        p.pop("_id")
        refus(lambda:db.loans.insert_one(p.copy()),"duplicate key")
        refus(lambda:db.loans.insert_one(dict(p,copyId=9,due=p["start"])),"validation")
    print("Règles validées",base)

if __name__=="__main__":
    acid()
    for moteur in ["PostgreSQL","MongoDB"]: regles(moteur)
