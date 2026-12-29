"""Scénario de bout en bout sur données vierges, dans chaque moteur."""
import os
from datetime import date
from tempfile import TemporaryDirectory
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from app.db import db, exiger_base_test, exiger_base_test_mongo, pg
from app.acces import enregistrer


def scenario(moteur):
    codes={"admin":"essai-administrateur","lecteur42":"essai-quarante-deux","lecteur24":"essai-vingt-quatre"}
    with TemporaryDirectory() as dossier, patch.dict(os.environ, {"FOLIO_ACCES": dossier+"/acces.json"}):
        for nom,code in codes.items():
            enregistrer(nom+"@folio.test",code)
        verifier_parcours(moteur,codes)


def verifier_parcours(moteur,codes):
    if moteur == "postgres":
        with pg() as c:
            exiger_base_test(c)
    else:
        exiger_base_test_mongo(db)
    os.environ["FOLIO_MOTEUR"]=moteur
    a=AppTest.from_file("app/interface.py",default_timeout=30).run()
    def ok():
        assert not a.exception and not a.error,(a.exception,a.error)
        assert not any(r.label=="Espace" for r in a.radio)
        assert not any(x.label=="Base de données" for x in a.selectbox)
    def clic(cle):
        a.button(key=cle).click().run()
        ok()
    def connexion(n):
        if a.session_state.vue!="Connexion": clic("navConnexion")
        identifiant="admin" if n=="admin" else "lecteur"+str(n)
        a.text_input[0].set_value(identifiant+"@folio.test")
        a.text_input[1].set_value(codes[identifiant])
        next(b for b in a.button if b.label=="Se connecter").click().run()
        ok()
        assert a.session_state.profil==n
    ok()
    clic("navConnexion")
    a.text_input[0].set_value("lecteur24@folio.test")
    a.text_input[1].set_value(codes["lecteur42"])
    next(b for b in a.button if b.label=="Se connecter").click().run()
    assert a.error and not any(b.key=="navGestion" for b in a.button)
    clic("navCatalogue")
    clic("navAccueil")
    clic("voir2001")
    clic("ajouter")
    clic("connexion_panier")
    connexion(42)
    # Le panier peut contenir un titre redevenu disponible entre deux visites.
    a.session_state.choix.append(1)
    a.button(key="confirmer").click().run()
    assert any("réservation confirmée" in s.value for s in a.success)
    assert any("Livre disponible" in e.value for e in a.error)
    assert a.session_state.choix==[1]
    clic("r1")
    clic("navRéservations")
    assert a.session_state.vue=="Réservations"
    assert not any(b.key=="navGestion" for b in a.button)
    clic("sortie")
    connexion("admin")
    a.date_input[0].set_value(date(2026, 12, 23)).run()
    ok()
    for m,x in [(1,6001),(24,6024)]:
        clic("navComptoir")
        a.selectbox[0].set_value("Retour").run()
        a.number_input[0].set_value(m)
        a.number_input[1].set_value(x)
        clic("act")
    clic("navParamètres")
    clic("navGestion")
    clic("sortie")
    connexion(42)
    assert any("6001" in str(v.proto) for v in a.get("html"))
    clic("navProfil")
    assert any(x.value=="Mes favoris" for x in a.subheader)
    clic("sortie")
    connexion(24)
    clic("payer")
    assert any("20 MAD" in s.value for s in a.success)
    print(moteur,"navigation, connexion, panier, retour, notification et paiement validés")
if __name__=="__main__":
    for moteur in ("postgres","mongo"): scenario(moteur)
