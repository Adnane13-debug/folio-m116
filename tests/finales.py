"""Scénarios métier identiques sur les deux bases de test."""
from datetime import date, timedelta
import sys

from psycopg.errors import ForeignKeyViolation, UniqueViolation
from pymongo.errors import DuplicateKeyError

from app.db import db, exiger_base_test, exiger_base_test_mongo, pg
from app.lectures import activites, avis_textes, chercher, chiffres, compte, details_prets, favoris, fiche
from app.service import agir, position_attente


def refuser(f, motif=""):
    try:
        f()
    except (ValueError, ForeignKeyViolation, UniqueViolation, DuplicateKeyError) as erreur:
        assert motif.casefold() in str(erreur).casefold(), erreur
    else:
        raise AssertionError("Cette opération devait être refusée.")


def verifier(moteur):
    if moteur == "PostgreSQL":
        with pg() as c:
            exiger_base_test(c)
    else:
        exiger_base_test_mongo(db)
    jour = date(2026, 12, 23)
    livre, copie = 11001, 31001
    a, b, c, d = (51001, 51002, 51003, 51004)

    def action(profil, code, m, x=0, quand=jour, **champs):
        return agir(moteur, profil, code, m, x, quand, **champs)

    def admin(code, m, x=0, **champs):
        return action("admin", code, m, x, **champs)

    for lecteur in (a, b, c, d):
        admin("lecteur", lecteur, nom="Lecteur de vérification")
    admin("modifier_lecteur", d, nom="Lecteur modifié")
    assert compte(moteur, d)[0][0] == "Lecteur modifié"
    admin("livre", 1, livre, nom="Atlas test", isbn="ATLAS-11001", auteur="Camille", genre="Essai")
    admin("modifier_livre", 1, livre, nom="Atlas du Maroc", isbn="ATLAS-11001", auteur="Camille", genre="Essai")
    admin("copie", copie, livre)
    assert chercher(moteur, "maroc ATLAS-11001 Camille", "Nouveautés", "Essai", True) == [livre]
    refuser(lambda: action(None, "lire", a), "autorisée")
    refuser(lambda: action(a, "favori", b, livre), "autorisée")
    refuser(lambda: action(a, "retirer", a, copie), "autorisée")
    refuser(lambda: action(a, "modifier_lecteur", a, nom="Intrus"), "autorisée")
    refuser(lambda: action(a, "reserver", a, livre), "disponible")
    action(a, "favori", a, livre)
    refuser(lambda: action(a, "favori", a, livre), "déjà")
    assert favoris(moteur, a) == [livre] and favoris(moteur, b) == []
    action(a, "defavori", a, livre)
    assert not favoris(moteur, a)
    action(a, "avis", a, livre, note=4, commentaire="Une lecture utile.")
    refuser(lambda: action(a, "avis", a, livre, note=5))
    assert avis_textes(moteur, livre) == [(4, "Une lecture utile.")]

    action(a, "demander", a, copie)
    assert details_prets(moteur, a)[copie, jour + timedelta(days=14)][1] is None
    refuser(lambda: action(a, "prolonger", a, copie), "non retiré")
    refuser(lambda: admin("retour", a, copie), "impossible")
    retrait = jour + timedelta(days=2)
    admin("retirer", a, copie, quand=retrait)
    assert details_prets(moteur, a)[copie, retrait + timedelta(days=14)] == (retrait, retrait, False)
    refuser(lambda: admin("retirer", a, copie, quand=retrait), "déjà")
    action(b, "reserver", b, livre)
    refuser(lambda: action(b, "reserver", b, livre), "déjà")
    refuser(lambda: action(a, "prolonger", a, copie, retrait), "attend")
    action(b, "annuler", b, livre)
    admin("suspendre", a)
    refuser(lambda: action(a, "prolonger", a, copie, retrait), "bloqué")
    admin("réactiver", a)
    refuser(lambda: action(a, "prolonger", a, copie, retrait + timedelta(days=15)), "retard")
    action(a, "prolonger", a, copie, retrait)
    refuser(lambda: action(a, "prolonger", a, copie, retrait), "déjà")

    admin("livre",1,livre+2,nom="Prêt parallèle",isbn="PAR-11003",auteur="Camille",genre="Essai")
    admin("copie",copie+2,livre+2)
    admin("emprunter",a,copie+2,quand=retrait+timedelta(days=18))
    for lecteur in (b,c,d):
        action(lecteur,"reserver",lecteur,livre)
    assert position_attente(moteur,c,livre)==2
    admin("retour", a, copie, quand=retrait+timedelta(days=24))
    assert compte(moteur,a)[3]==6
    refuser(lambda: action(a, "prolonger", a, copie+2, retrait+timedelta(days=24)), "bloqué")
    assert compte(moteur,b)[1]==[(livre,copie)]
    admin("suspendre",c)
    action(b,"annuler",b,livre)
    assert compte(moteur,c)[1]==[(livre,None)]
    assert compte(moteur,d)[1]==[(livre,copie)]
    admin("retirer",d,copie,quand=retrait+timedelta(days=25))
    assert compte(moteur,d)[1]==[]
    refuser(lambda: admin("supprimer_copie",copie,livre))
    refuser(lambda: admin("supprimer_livre",1,livre))
    refuser(lambda: admin("supprimer_lecteur",a))
    refuser(lambda: admin("emprunter", a, copie), "impayée")
    admin("payer",a)
    assert compte(moteur,a)[3]==0
    assert next(pret[4:] for pret in compte(moteur,a)[2] if pret[1]==copie)==(6,True)
    admin("annuler",c,livre)
    admin("supprimer_lecteur",b)
    refuser(lambda: admin("lecteur",b,nom="Nouvel adhérent"),"utilisé")

    admin("livre",1,livre+1,nom="Ouvrage jetable",isbn="JET-11002",auteur="Camille",genre="Essai")
    admin("copie",copie+1,livre+1)
    admin("supprimer_copie",copie+1,livre+1)
    admin("supprimer_livre",1,livre+1)
    assert chercher(moteur,"JET-11002")==[]
    assert fiche(moteur,livre)[0]==[(copie,"sorti")]
    assert chiffres(moteur,jour)[0][0]>0
    evenements=activites(moteur)
    assert {a for _,a,_,_ in evenements} >= {
        "livre","modifier_livre","supprimer_livre","lecteur","modifier_lecteur","supprimer_lecteur",
        "copie","supprimer_copie","suspendre","réactiver","payer","demander","retirer","prolonger",
        "retour","reserver","annuler","avis","favori","defavori"}
    assert any(acteur==f"lecteur:{a}" and action=="prolonger" for acteur,action,_,_ in evenements)
    assert sum(action=="prolonger" for _,action,_,_ in evenements)==1
    print(moteur, ": phase 4 métier validée (droits, recherche, renouvellement, retrait, FIFO, historique, journal).")


if __name__ == "__main__" and sys.argv[1:] == ["integrite"]:
    from data.mongo import charger_mongo, vider_test_mongo
    from tests.integrite import audit
    with pg() as connexion:
        exiger_base_test(connexion)
    vider_test_mongo()
    charger_mongo()
    audit()
    verifier("PostgreSQL")
    verifier("MongoDB")
