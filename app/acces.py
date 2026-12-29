"""Codes distincts pour les comptes locaux ; aucun code commun aux lecteurs."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sys


def fichier():
    return Path(os.getenv("FOLIO_ACCES", str(Path(__file__).resolve().parent.parent / ".folio/acces.json")))


def lire():
    chemin = fichier()
    return json.loads(chemin.read_text(encoding="utf8")) if chemin.exists() else {}


def empreinte(code, sel):
    return hashlib.scrypt(code.encode(), salt=bytes.fromhex(sel), n=16384, r=8, p=1).hex()


def verifier(email, code):
    compte = lire().get(email)
    if not compte or len(code) > 128:
        return False
    return hmac.compare_digest(compte["hash"], empreinte(code, compte["salt"]))


def enregistrer(email, code):
    comptes = lire()
    sel = secrets.token_hex(16)
    comptes[email] = {"salt": sel, "hash": empreinte(code, sel)}
    chemin = fichier()
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_suffix(".tmp")
    provisoire.write_text(json.dumps(comptes), encoding="utf8")
    provisoire.chmod(0o600)
    provisoire.replace(chemin)


if __name__ == "__main__":
    if len(sys.argv) != 2 or not re.fullmatch(r"admin|[1-9][0-9]{0,8}", sys.argv[1]):
        sys.exit("Usage : python -m app.acces admin|numéro-adhérent")
    identifiant = sys.argv[1]
    email = ("admin" if identifiant == "admin" else "lecteur" + identifiant) + "@folio.test"
    code = secrets.token_urlsafe(18)
    enregistrer(email, code)
    print(f"Code local pour {email} : {code}")
