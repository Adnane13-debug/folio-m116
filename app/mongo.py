"""Opérations métier MongoDB ; toutes les écritures utilisent la même session."""
from datetime import timedelta


def verrouiller_lecteur(base, session, lecteur):
    # Deux transactions du même lecteur doivent écrire ce même document.
    # Le pilote rejoue un conflit avant de recompter les prêts actifs.
    membre = base.members.find_one_and_update(
        {"_id": lecteur}, {"$inc": {"version": 1}}, session=session
    )
    if membre is None:
        raise ValueError("Adhérent inconnu")
    return membre


def lire_exemplaire(base, session, copie):
    livre = base.books.find_one({"copies.id": copie}, session=session)
    if livre is None:
        raise ValueError("Livre ou exemplaire inconnu")
    exemplaire = next(v for v in livre["copies"] if v["id"] == copie)
    return livre, exemplaire["status"]


def emprunter(base, session, lecteur, copie, jour, remettre=True):
    livre, etat = lire_exemplaire(base, session, copie)
    membre = verrouiller_lecteur(base, session, lecteur)
    if membre["suspended"]:
        raise ValueError("Adhérent suspendu")
    if base.loans.find_one({"memberId": lecteur, "paid": False}, session=session):
        raise ValueError("Pénalité impayée")
    if base.loans.count_documents({"memberId": lecteur, "status": "actif"}, session=session) >= 3:
        raise ValueError("Limite de trois prêts")
    droit = {"memberId": lecteur, "copyId": copie}
    if etat == "sorti" or (etat == "reserve" and droit not in livre["queue"]):
        raise ValueError("Exemplaire indisponible")
    if etat == "libre":
        attente = prochain(base, session, livre)
        if attente and attente["memberId"] != lecteur:
            raise ValueError("Un lecteur en attente est prioritaire.")
        if attente:
            droit = attente

    base.books.update_one(
        {"_id": livre["_id"], "copies.id": copie},
        {"$set": {"copies.$.status": "sorti"}, "$pull": {"queue": droit}},
        session=session,
    )
    fin = jour + timedelta(days=14)
    base.loans.insert_one(
        {"memberId": lecteur, "bookId": livre["_id"], "copyId": copie,
         "start": jour, "due": fin, "returned": None, "status": "actif",
         "amount": 0, "paid": True, "renewed": False, "collectedAt": jour if remettre else None},
        session=session,
    )
    return f"Échéance {fin.date()}"


def retourner(base, session, lecteur, copie, jour):
    livre, _ = lire_exemplaire(base, session, copie)
    verrouiller_lecteur(base, session, lecteur)
    pret = base.loans.find_one(
        {"memberId": lecteur, "copyId": copie, "status": "actif"}, session=session
    )
    if pret is None or pret.get("collectedAt", pret["start"]) is None or jour < pret["start"]:
        raise ValueError("Retour impossible")

    retard = max(0, (jour - pret["due"]).days)
    base.loans.update_one(
        {"_id": pret["_id"]},
        {"$set": {"returned": jour, "status": "clos", "amount": retard * 2, "paid": retard == 0}},
        session=session,
    )
    attribuer(base, session, livre, copie)
    return f"{retard} jours de retard, {retard * 2} MAD"


def prochain(base, session, livre):
    # L'ordre du tableau est FIFO ; les personnes bloquées gardent leur rang.
    for r in livre["queue"]:
        if r["copyId"] is not None:
            continue
        m = r["memberId"]
        if not base.members.find_one({"_id": m, "suspended": False}, session=session):
            continue
        if base.loans.find_one({"memberId": m, "paid": False}, session=session):
            continue
        if base.loans.count_documents({"memberId": m, "status": "actif"}, session=session) < 3:
            return r
    return None


def attribuer(base, session, livre, copie):
    attente = prochain(base, session, livre)
    etat = "libre"
    if attente is not None:
        base.books.update_one(
            {"_id": livre["_id"], "queue": {"$elemMatch": attente}},
            {"$set": {"queue.$.copyId": copie}},
            session=session,
        )
        etat = "reserve"
    base.books.update_one(
        {"_id": livre["_id"], "copies.id": copie},
        {"$set": {"copies.$.status": etat}},
        session=session,
    )


def reserver(base, session, lecteur, ouvrage):
    livre = base.books.find_one({"_id": ouvrage}, session=session)
    if livre is None:
        raise ValueError("Livre ou exemplaire inconnu")
    verrouiller_lecteur(base, session, lecteur)
    if not livre["copies"]:
        raise ValueError("Aucun exemplaire enregistré.")
    if any(c["status"] == "libre" for c in livre["copies"]):
        raise ValueError("Livre disponible")
    if any(r["memberId"] == lecteur for r in livre["queue"]):
        raise ValueError("Réservation déjà présente")
    base.books.update_one(
        {"_id": ouvrage},
        {"$push": {"queue": {"memberId": lecteur, "copyId": None}}},
        session=session,
    )
    return "Réservation enregistrée"


def annuler(base, session, lecteur, ouvrage):
    livre = base.books.find_one({"_id": ouvrage}, session=session)
    if livre is None:
        raise ValueError("Livre inconnu.")
    verrouiller_lecteur(base, session, lecteur)
    attente = next((r for r in livre["queue"] if r["memberId"] == lecteur), None)
    if attente is None:
        raise ValueError("Cette réservation n’existe plus.")
    base.books.update_one({"_id": ouvrage}, {"$pull": {"queue": {"memberId": lecteur}}}, session=session)
    livre["queue"].remove(attente)
    if attente["copyId"] is not None:
        attribuer(base, session, livre, attente["copyId"])
    return "Réservation annulée."


def prolonger(base, session, lecteur, copie, jour):
    livre, _ = lire_exemplaire(base, session, copie)
    membre = verrouiller_lecteur(base, session, lecteur)
    if membre["suspended"] or base.loans.find_one({"memberId": lecteur, "paid": False}, session=session):
        raise ValueError("Compte bloqué.")
    # Écrire le livre est nécessaire : une réservation concurrente doit provoquer un conflit.
    base.books.update_one({"_id": livre["_id"]}, {"$inc": {"version": 1}}, session=session)
    if any(r["memberId"] != lecteur for r in livre["queue"]):
        raise ValueError("Un autre lecteur attend cet ouvrage.")
    pret = base.loans.find_one(
        {"copyId": copie, "memberId": lecteur, "status": "actif"}, session=session
    )
    if (not pret or pret.get("collectedAt", pret["start"]) is None or pret.get("renewed")
            or not pret["start"] <= jour <= pret["due"]):
        raise ValueError("Prêt non retiré, en retard ou déjà prolongé.")
    fin = pret["due"] + timedelta(days=7)
    base.loans.update_one({"_id": pret["_id"]}, {"$set": {"renewed": True, "due": fin}}, session=session)
    return f"Prêt prolongé jusqu’au {fin.date()}."


def retirer(base, session, lecteur, copie, jour):
    livre, _ = lire_exemplaire(base, session, copie)
    membre = verrouiller_lecteur(base, session, lecteur)
    pret = base.loans.find_one(
        {"copyId": copie, "memberId": lecteur, "status": "actif"}, session=session
    )
    if pret is None:
        if {"memberId": lecteur, "copyId": copie} not in livre["queue"]:
            raise ValueError("Aucun retrait à confirmer pour ce lecteur.")
        return emprunter(base, session, lecteur, copie, jour)
    if pret.get("collectedAt", pret["start"]) is not None or jour < pret["start"]:
        raise ValueError("Retrait déjà confirmé ou date incorrecte.")
    if membre["suspended"] or base.loans.find_one({"memberId": lecteur, "paid": False}, session=session):
        raise ValueError("Compte bloqué.")
    fin = jour + timedelta(days=14)
    base.loans.update_one(
        {"_id": pret["_id"]}, {"$set": {"collectedAt": jour, "start": jour, "due": fin}}, session=session
    )
    return f"Retrait confirmé. Échéance {fin.date()}."
