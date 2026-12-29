"""Point d'entrée des opérations et contrôle des droits de la session."""
from datetime import date, datetime, timezone

from app.db import client, db, pg
from app import mongo, postgres


def journal_pg(c, acteur, action, lecteur, cible):
    c.execute("INSERT INTO activity_logs (actor, action, description) VALUES (%s, %s, %s)",
              (acteur, action, f"Référence {lecteur} · cible {cible}"))


def journal_mongo(session, acteur, action, lecteur, cible):
    db.activity_logs.insert_one(
        {"actor": acteur, "action": action, "description": f"Référence {lecteur} · cible {cible}",
         "createdAt": datetime.now(timezone.utc)}, session=session
    )


def operation(moteur, action, m, x, j=None, acteur="admin"):
    jour = j or date.today()
    module = postgres if moteur == "PostgreSQL" else mongo
    actions = {"emprunter": module.emprunter, "demander": module.emprunter,
               "retour": module.retourner, "reserver": module.reserver,
               "annuler": module.annuler, "prolonger": module.prolonger, "retirer": module.retirer}
    if action not in actions:
        raise ValueError("Action inconnue.")
    fonction = actions[action]

    def appliquer(args, date_pret):
        if action in ("reserver", "annuler"):
            return fonction(*args, m, x)
        if action == "demander":
            return fonction(*args, m, x, date_pret, remettre=False)
        return fonction(*args, m, x, date_pret)

    if moteur == "PostgreSQL":
        with pg() as c, c.transaction():
            resultat = appliquer((c,), jour)
            journal_pg(c, acteur, action, m, x)
            return resultat

    def transaction(session):
        resultat = appliquer((db, session), datetime.combine(jour, datetime.min.time()))
        journal_mongo(session, acteur, action, m, x)
        return resultat

    with client.start_session() as session:
        return session.with_transaction(transaction)


def annuler_attente(moteur, m, i):
    return operation(moteur, "annuler", m, i)


def position_attente(moteur, m, i):
    if moteur == "PostgreSQL":
        with pg() as c:
            return c.execute("""SELECT count(*) FROM reservations r JOIN reservations moi
                ON moi.book_id = r.book_id WHERE moi.book_id = %s AND moi.member_id = %s
                AND moi.copy_id IS NULL AND r.id <= moi.id AND r.copy_id IS NULL""", (i, m)).fetchone()[0]
    livre = db.books.find_one({"_id": i}, {"queue": 1})
    attente = [r["memberId"] for r in livre["queue"] if r["copyId"] is None] if livre else []
    return attente.index(m) + 1 if m in attente else 0


MOUVEMENTS = {"emprunter", "demander", "retour", "reserver", "annuler", "prolonger", "retirer"}
CLIENT = {"demander", "reserver", "annuler", "prolonger", "avis", "payer", "favori", "defavori"}
GESTION = {"livre", "modifier_livre", "supprimer_livre", "copie", "supprimer_copie",
           "lecteur", "modifier_lecteur", "supprimer_lecteur", "suspendre", "réactiver",
           "avis", "payer", "favori", "defavori"}


def agir(moteur, profil, action, m, x=0, jour=None, **champs):
    """Frontière de l'interface : le profil provient de la session authentifiée."""
    if profil != "admin" and (type(profil) is not int or profil != m or action not in CLIENT):
        raise ValueError("Action non autorisée.")
    acteur = "admin" if profil == "admin" else f"lecteur:{profil}"
    if action in MOUVEMENTS:
        return operation(moteur, action, m, x, jour, acteur)
    return gestion(moteur, action, m, x, acteur=acteur, **champs)


def gestion(moteur, action, m, x=0, nom="", isbn="", auteur="", genre="", note=5, commentaire="", acteur="admin"):
    from app.gestion import gestion_pg, gestion_mongo

    if action not in GESTION:
        raise ValueError("Action inconnue.")
    if action == "supprimer_lecteur":
        x = 0
    if action in ("livre", "modifier_livre", "lecteur", "modifier_lecteur") and not nom.strip():
        raise ValueError("Renseignez le nom ou le titre.")
    if action in ("livre", "modifier_livre") and not all(v.strip() for v in (isbn, auteur, genre)):
        raise ValueError("Compléter ISBN, auteur et catégorie.")
    if len(commentaire) > 1000:
        raise ValueError("L’avis doit contenir au plus 1 000 caractères.")
    args = (action, m, x, nom.strip(), isbn.strip(), auteur.strip(), genre.strip(), note, commentaire.strip())
    if moteur == "PostgreSQL":
        with pg() as c, c.transaction():
            gestion_pg(c, *args)
            journal_pg(c, acteur, action, m, x)
        return

    def transaction(session):
        gestion_mongo(db, session, *args)
        journal_mongo(session, acteur, action, m, x)

    with client.start_session() as session:
        session.with_transaction(transaction)
