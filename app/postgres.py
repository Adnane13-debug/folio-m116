"""Transactions PostgreSQL ; l'appelant ouvre et valide la transaction."""
from datetime import timedelta


def verrouiller(c, livre, lecteur):
    # Même ordre partout : livre, adhérent, exemplaire, puis lignes du prêt.
    if not c.execute("SELECT id FROM books WHERE id = %s FOR UPDATE", (livre,)).fetchone():
        raise ValueError("Livre ou exemplaire inconnu")
    membre = c.execute(
        "SELECT suspended FROM members WHERE id = %s FOR UPDATE", (lecteur,)
    ).fetchone()
    if membre is None:
        raise ValueError("Adhérent inconnu")
    return membre[0]


def verrouiller_exemplaire(c, lecteur, copie):
    ligne = c.execute("SELECT book_id FROM copies WHERE id = %s", (copie,)).fetchone()
    if ligne is None:
        raise ValueError("Livre ou exemplaire inconnu")
    livre = ligne[0]
    suspendu = verrouiller(c, livre, lecteur)
    etat = c.execute(
        "SELECT status FROM copies WHERE id = %s AND book_id = %s FOR UPDATE",
        (copie, livre),
    ).fetchone()
    if etat is None:
        raise ValueError("Livre ou exemplaire inconnu")
    return livre, suspendu, etat[0]


def emprunter(c, lecteur, copie, jour, remettre=True):
    livre, suspendu, etat = verrouiller_exemplaire(c, lecteur, copie)
    if suspendu:
        raise ValueError("Adhérent suspendu")
    if c.execute(
        """SELECT 1 FROM penalties p JOIN loans l ON l.id = p.loan_id
           WHERE l.member_id = %s AND NOT p.paid LIMIT 1""", (lecteur,)
    ).fetchone():
        raise ValueError("Pénalité impayée")
    actifs, = c.execute(
        "SELECT count(*) FROM loans WHERE member_id = %s AND returned IS NULL", (lecteur,)
    ).fetchone()
    if actifs >= 3:
        raise ValueError("Limite de trois prêts")
    if etat == "sorti" or (etat == "reserve" and not c.execute(
        "SELECT 1 FROM reservations WHERE copy_id = %s AND member_id = %s", (copie, lecteur)
    ).fetchone()):
        raise ValueError("Exemplaire indisponible")
    if etat == "libre":
        attente = prochain(c, livre)
        if attente and attente[1] != lecteur:
            raise ValueError("Un lecteur en attente est prioritaire.")
        if attente:
            c.execute("DELETE FROM reservations WHERE id = %s", (attente[0],))

    echeance = jour + timedelta(days=14)
    c.execute("DELETE FROM reservations WHERE copy_id = %s AND member_id = %s", (copie, lecteur))
    c.execute(
        """INSERT INTO loans (copy_id, member_id, start_date, due_date, collected_at)
           VALUES (%s, %s, %s, %s, %s)""",
        (copie, lecteur, jour, echeance, jour if remettre else None),
    )
    c.execute("UPDATE copies SET status = 'sorti' WHERE id = %s", (copie,))
    return f"Échéance {echeance}"


def retourner(c, lecteur, copie, jour):
    livre, _, _ = verrouiller_exemplaire(c, lecteur, copie)
    pret = c.execute(
        """SELECT id, start_date, due_date FROM loans
           WHERE copy_id = %s AND member_id = %s AND returned IS NULL
             AND collected_at IS NOT NULL FOR UPDATE""",
        (copie, lecteur),
    ).fetchone()
    if pret is None or jour < pret[1]:
        raise ValueError("Retour impossible")

    pret_id, _, echeance = pret
    retard = max(0, (jour - echeance).days)
    c.execute("UPDATE loans SET returned = %s WHERE id = %s", (jour, pret_id))
    if retard:
        c.execute("INSERT INTO penalties (loan_id, amount) VALUES (%s, %s)", (pret_id, retard * 2))

    attribuer(c, livre, copie)
    return f"{retard} jours de retard, {retard * 2} MAD"


def prochain(c, livre):
    # Éligibilité au moment de la remise en file. Les autres gardent leur rang.
    return c.execute(
        """SELECT r.id, r.member_id FROM reservations r JOIN members m ON m.id = r.member_id
           WHERE r.book_id = %s AND r.copy_id IS NULL AND NOT m.suspended
             AND (SELECT count(*) FROM loans l WHERE l.member_id = m.id AND l.returned IS NULL) < 3
             AND NOT EXISTS (SELECT 1 FROM loans l JOIN penalties p ON p.loan_id = l.id
                             WHERE l.member_id = m.id AND NOT p.paid)
           ORDER BY r.id LIMIT 1 FOR UPDATE OF r""", (livre,)
    ).fetchone()


def attribuer(c, livre, copie):
    attente = prochain(c, livre)
    etat = "libre"
    if attente:
        c.execute("UPDATE reservations SET copy_id = %s WHERE id = %s", (copie, attente[0]))
        etat = "reserve"
    c.execute("UPDATE copies SET status = %s WHERE id = %s", (etat, copie))


def reserver(c, lecteur, livre):
    verrouiller(c, livre, lecteur)
    if not c.execute("SELECT 1 FROM copies WHERE book_id = %s LIMIT 1", (livre,)).fetchone():
        raise ValueError("Aucun exemplaire enregistré.")
    if c.execute(
        "SELECT 1 FROM copies WHERE book_id = %s AND status = 'libre' LIMIT 1", (livre,)
    ).fetchone():
        raise ValueError("Livre disponible")
    if c.execute(
        "SELECT 1 FROM reservations WHERE book_id = %s AND member_id = %s", (livre, lecteur)
    ).fetchone():
        raise ValueError("Réservation déjà présente")
    c.execute("INSERT INTO reservations (book_id, member_id) VALUES (%s, %s)", (livre, lecteur))
    return "Réservation enregistrée"


def annuler(c, lecteur, livre):
    verrouiller(c, livre, lecteur)
    ligne = c.execute(
        "DELETE FROM reservations WHERE book_id = %s AND member_id = %s RETURNING copy_id",
        (livre, lecteur),
    ).fetchone()
    if ligne is None:
        raise ValueError("Cette réservation n’existe plus.")
    if ligne[0] is not None:
        attribuer(c, livre, ligne[0])
    return "Réservation annulée."


def prolonger(c, lecteur, copie, jour):
    livre, suspendu, _ = verrouiller_exemplaire(c, lecteur, copie)
    if suspendu or c.execute(
        """SELECT 1 FROM loans l JOIN penalties p ON p.loan_id = l.id
           WHERE l.member_id = %s AND NOT p.paid LIMIT 1""", (lecteur,)
    ).fetchone():
        raise ValueError("Compte bloqué.")
    if c.execute(
        "SELECT 1 FROM reservations WHERE book_id = %s AND member_id <> %s LIMIT 1",
        (livre, lecteur),
    ).fetchone():
        raise ValueError("Un autre lecteur attend cet ouvrage.")
    ligne = c.execute(
        """UPDATE loans SET renewed = true, due_date = due_date + 7
           WHERE copy_id = %s AND member_id = %s AND returned IS NULL
             AND NOT renewed AND collected_at IS NOT NULL AND %s BETWEEN start_date AND due_date
           RETURNING due_date""", (copie, lecteur, jour),
    ).fetchone()
    if ligne is None:
        raise ValueError("Prêt non retiré, en retard ou déjà prolongé.")
    return f"Prêt prolongé jusqu’au {ligne[0]}."


def retirer(c, lecteur, copie, jour):
    _, suspendu, _ = verrouiller_exemplaire(c, lecteur, copie)
    pret = c.execute(
        "SELECT id, start_date, collected_at FROM loans WHERE copy_id = %s AND member_id = %s AND returned IS NULL",
        (copie, lecteur),
    ).fetchone()
    if pret is None:
        # Un retrait sur réservation attribuée exige le droit de ce lecteur.
        if not c.execute("SELECT 1 FROM reservations WHERE copy_id = %s AND member_id = %s",
                         (copie, lecteur)).fetchone():
            raise ValueError("Aucun retrait à confirmer pour ce lecteur.")
        return emprunter(c, lecteur, copie, jour)
    if pret[2] is not None or jour < pret[1]:
        raise ValueError("Retrait déjà confirmé ou date incorrecte.")
    if suspendu or c.execute(
        """SELECT 1 FROM loans l JOIN penalties p ON p.loan_id = l.id
           WHERE l.member_id = %s AND NOT p.paid LIMIT 1""", (lecteur,)
    ).fetchone():
        raise ValueError("Compte bloqué.")
    echeance = jour + timedelta(days=14)
    c.execute("UPDATE loans SET collected_at = %s, start_date = %s, due_date = %s WHERE id = %s",
              (jour, jour, echeance, pret[0]))
    return f"Retrait confirmé. Échéance {echeance}."
