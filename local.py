"""Lance les serveurs dédiés à Folio et les arrête en fin de session."""
import os,sys,shutil,subprocess as sp,socket,time,secrets,signal
from pathlib import Path
from contextlib import contextmanager, ExitStack
import psycopg
from pymongo import MongoClient
from pymongo.errors import PyMongoError
racine=Path(__file__).resolve().parent
os.chdir(racine)
action = sys.argv[1] if len(sys.argv) > 1 else "setup"
double_test = action in ("integrite-test", "validation-bench", "benchmarks")
if not double_test and action not in ("setup", "init-pg", "cycle", "controle", "parcours", "init-mongo", "cycle-mongo"):
    sys.exit("Actions : setup, init-pg, cycle, controle, parcours, init-mongo, cycle-mongo, integrite-test, validation-bench, benchmarks.")
test_pg = double_test or action in ("cycle", "parcours")
test_mongo = double_test or action == "cycle-mongo"
dossier=racine/".folio"
if test_pg:
    dossier = dossier / "test-postgresql"
if test_mongo and not test_pg:
    dossier = dossier / "test-mongodb"
dossier.mkdir(exist_ok=True)
cluster=dossier/"pg"
dossier_mongo=racine/".folio"/"test-mongodb" if test_mongo else dossier
mongo=dossier_mongo/"mongo"
cle=dossier/"secret"
if not Path(".env").exists(): shutil.copy(".env.example",".env")
for ligne in Path(".env").read_text(encoding="utf-8-sig").splitlines():
    if ligne.startswith("FOLIO_MOTEUR="): os.environ["FOLIO_MOTEUR"]=ligne.split("=",1)[1].strip()
if os.getenv("FOLIO_MOTEUR") not in ("postgres","mongo"): sys.exit("Choisir postgres ou mongo dans .env")
port_pg = 55433 if test_pg else 55432
nom_base = "m116_test_pg" if test_pg else "m116"
port_mongo = 27028 if test_mongo else 27027
nom_mongo = "m116_test_mongo" if test_mongo else "m116"
avec_mongo = test_mongo or action in ("controle", "init-mongo") or (
    action == "setup" and os.environ["FOLIO_MOTEUR"] == "mongo"
)
avec_pg = test_pg or not avec_mongo or action == "controle"
os.environ.update(PGHOST="127.0.0.1",PGPORT=str(port_pg),PGUSER="postgres",PGDATABASE=nom_base,
                  FOLIO_PG_DATABASE=nom_base,MONGO_HOST="127.0.0.1",FOLIO_MONGO_PORT=str(port_mongo),
                  FOLIO_MONGO_DATABASE=nom_mongo,
                  PYTHONPATH=str(racine),PYTHONUTF8="1",CATALOGUE="reel")
port_web=os.getenv("FOLIO_WEB_PORT","8502")
def outil(n):
    chemin=shutil.which(n)
    if chemin: return chemin
    rac=Path(os.getenv("ProgramFiles","C:/Program Files"))
    produit="MongoDB/Server" if n=="mongod" else "PostgreSQL"
    choix=sorted((rac/produit).glob("*/bin/"+n+".exe"),reverse=True)
    if choix: return str(choix[0])
    sys.exit("Programme absent du PATH : "+n+". Voir README.md.")
def execute(*args):
    sp.run(list(map(str,args)),check=True)
def python(*args): execute(sys.executable,*args)
@contextmanager
def verrou_session():
    verrou=open(dossier/"session.lock","a+b")
    try:
        if os.name=="nt":
            import msvcrt
            verrou.seek(0)
            msvcrt.locking(verrou.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(verrou,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError: sys.exit("Folio est déjà ouvert dans ce dossier.")
    try:
        yield
    finally:
        verrou.close()


def port_libre(port):
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", port)) == 0:
            sys.exit(f"Port {port} occupé. Aucun serveur existant ne sera modifié.")


@contextmanager
def serveur_pg():
    if (cluster/"postmaster.pid").exists(): sys.exit("Une instance existe déjà. Vérifier .folio/pg.log avant toute relance.")
    port_libre(port_pg)
    pgctl = outil("pg_ctl")
    if not (cluster/"PG_VERSION").exists():
        if not test_pg and action != "init-pg":
            sys.exit("Cluster PostgreSQL absent. Initialiser explicitement avec init-pg.")
        init = outil("initdb")
        cle.write_text(secrets.token_hex(24),encoding="ascii")
        cle.chmod(0o600)
        execute(init,"-U","postgres","-D",cluster,"-E","UTF8","--locale=C","--auth=scram-sha-256","--pwfile="+str(cle))
    os.environ["PGPASSWORD"]=cle.read_text().strip()
    options=f"-h 127.0.0.1 -p {port_pg}"+(" -c unix_socket_directories='' " if os.name!="nt" else "")
    execute(pgctl,"-D",cluster,"-l",dossier/"pg.log","-o",options,"-w","start")
    try:
        if test_pg or action == "init-pg":
            from psycopg import sql
            with psycopg.connect(dbname="postgres", autocommit=True) as c:
                if not c.execute("SELECT 1 FROM pg_database WHERE datname = %s", (nom_base,)).fetchone():
                    c.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(nom_base)))
        yield
    finally:
        execute(pgctl,"-D",cluster,"-m","fast","-w","stop")


@contextmanager
def serveur_mongo():
    port_libre(port_mongo)
    initialisation = test_mongo or action == "init-mongo"
    if initialisation:
        mongo.mkdir(parents=True, exist_ok=True)
    elif not (mongo / "WiredTiger").exists():
        raise RuntimeError("Instance MongoDB non initialisée. Utiliser init-mongo.")

    mongod = outil("mongod")
    options = [mongod, "--dbpath", str(mongo), "--logpath", str(dossier_mongo / "mongo.log"),
               "--logappend", "--bind_ip", "127.0.0.1", "--port", str(port_mongo),
               "--replSet", "rs0", "--wiredTigerCacheSizeGB", "0.3"]
    if os.name != "nt":
        options.append("--nounixsocket")
    proc = sp.Popen(options)
    try:
        with MongoClient("127.0.0.1", port_mongo, directConnection=True, serverSelectionTimeoutMS=1500) as cl:
            for _ in range(60):
                if proc.poll() is not None: raise RuntimeError("Consulter .folio/mongo.log")
                try:
                    r=cl.admin.command("hello")
                    if not r.get("setName"):
                        if not initialisation:
                            raise RuntimeError("Replica set absent. Utiliser init-mongo.")
                        cl.admin.command("replSetInitiate",{"_id":"rs0","members":[{"_id":0,"host":f"localhost:{port_mongo}"}]})
                    elif r.get("isWritablePrimary"): break
                except PyMongoError: pass
                time.sleep(1)
            else: raise RuntimeError("Serveur documentaire indisponible, voir .folio/mongo.log")
        yield
    finally:
        if proc and proc.poll() is None:
            try:
                with MongoClient("127.0.0.1",port_mongo,directConnection=True,serverSelectionTimeoutMS=2000) as cl:
                    cl.admin.command("shutdown",force=True)
            except PyMongoError: pass
            try: proc.wait(timeout=15)
            except sp.TimeoutExpired: proc.terminate()
if __name__=="__main__":
    with verrou_session(), ExitStack() as serveurs:
        if avec_pg:
            serveurs.enter_context(serveur_pg())
        if avec_mongo:
            serveurs.enter_context(serveur_mongo())
        if action == "init-pg":
            python("-m", "data.seed")
        if action in ("cycle", "parcours"):
            python("cycle.py", action)
        if action == "init-mongo":
            python("-m", "data.mongo")
        if action == "cycle-mongo":
            python("-m", "tests.mongodb")
        if action == "integrite-test":
            python("reset.py")
            python("-m", "tests.finales", "integrite")
        if action == "validation-bench":
            python("-m", "tests.validation_bench")
        if action == "benchmarks":
            python("-m", "benchmarks.mesure")
        if action=="controle":
            python("-m","tests.integrite")
            python("-m","tests.parite")
        if action=="setup":
            python("-m","streamlit","run","app/interface.py","--server.address=127.0.0.1",f"--server.port={port_web}","--server.headless=true","--browser.gatherUsageStats=false")
