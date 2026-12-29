"""Catalogue, adhérents, avis, favoris et pénalités dans les transactions du service."""
from datetime import datetime, timezone
from app.mongo import verrouiller_lecteur


def exister(resultat, message):
    if not resultat:
        raise ValueError(message)


def gestion_pg(c, action, m, x, nom, isbn, auteur, genre, note, commentaire):
    if action in ("livre", "modifier_livre"):
        c.execute("INSERT INTO authors (name) VALUES (%s) ON CONFLICT (name) DO NOTHING", (auteur,))
        c.execute("INSERT INTO categories (name) VALUES (%s) ON CONFLICT (name) DO NOTHING", (genre,))
        if action == "livre":
            c.execute("INSERT INTO books SELECT %s, %s, %s, id, '{}' FROM categories WHERE name = %s",
                      (x, isbn, nom, genre))
        else:
            exister(c.execute("""UPDATE books SET title = %s, isbn = %s,
                category_id = (SELECT id FROM categories WHERE name = %s) WHERE id = %s""",
                (nom, isbn, genre, x)).rowcount, "Livre inconnu.")
            c.execute("DELETE FROM book_authors WHERE book_id = %s", (x,))
        c.execute("INSERT INTO book_authors SELECT %s, id FROM authors WHERE name = %s", (x, auteur))
    elif action == "supprimer_livre":
        exister(c.execute("SELECT id FROM books WHERE id = %s FOR UPDATE", (x,)).fetchone(), "Livre inconnu.")
        c.execute("DELETE FROM book_authors WHERE book_id = %s", (x,))
        c.execute("DELETE FROM books WHERE id = %s", (x,))
    elif action in ("copie", "supprimer_copie"):
        exister(c.execute("SELECT id FROM books WHERE id = %s FOR UPDATE", (x,)).fetchone(), "Livre inconnu.")
        if action == "supprimer_copie":
            exister(c.execute("DELETE FROM copies WHERE id = %s AND book_id = %s", (m, x)).rowcount,
                    "Exemplaire inconnu.")
        else:
            if c.execute("SELECT 1 FROM reservations WHERE book_id = %s AND copy_id IS NULL", (x,)).fetchone():
                raise ValueError("File en attente.")
            c.execute("INSERT INTO copies VALUES (%s, %s, 'libre')", (m, x))
    elif action == "lecteur":
        if c.execute("SELECT id FROM members WHERE id = %s FOR UPDATE", (m,)).fetchone():
            raise ValueError("Cet adhérent existe déjà.")
        if c.execute("""SELECT 1 FROM activity_logs WHERE action = 'supprimer_lecteur'
                         AND description = %s LIMIT 1""", (f"Référence {m} · cible 0",)).fetchone():
            raise ValueError("Cet identifiant d’adhérent a déjà été utilisé.")
        c.execute("INSERT INTO members VALUES (%s, %s, false)", (m, nom))
    elif action == "modifier_lecteur":
        exister(c.execute("UPDATE members SET name = %s WHERE id = %s", (nom, m)).rowcount, "Adhérent inconnu.")
    elif action == "supprimer_lecteur":
        exister(c.execute("DELETE FROM members WHERE id = %s", (m,)).rowcount, "Adhérent inconnu.")
    elif action in ("suspendre", "réactiver"):
        exister(c.execute("UPDATE members SET suspended = %s WHERE id = %s",
                          (action == "suspendre", m)).rowcount, "Adhérent inconnu.")
    elif action == "avis":
        c.execute("INSERT INTO reviews (member_id, book_id, rating, comment) VALUES (%s, %s, %s, %s)",
                  (m, x, note, commentaire))
    elif action == "favori":
        exister(c.execute("INSERT INTO favorites (member_id, book_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                          (m, x)).rowcount, "Ce favori existe déjà.")
    elif action == "defavori":
        exister(c.execute("DELETE FROM favorites WHERE member_id = %s AND book_id = %s",
                          (m, x)).rowcount, "Favori introuvable.")
    elif action == "payer":
        exister(c.execute("SELECT id FROM members WHERE id = %s FOR UPDATE", (m,)).fetchone(), "Adhérent inconnu.")
        exister(c.execute("""UPDATE penalties p SET paid = true FROM loans l
            WHERE p.loan_id = l.id AND l.member_id = %s AND NOT p.paid""", (m,)).rowcount, "Aucune pénalité à régler.")


def gestion_mongo(base, s, action, m, x, nom, isbn, auteur, genre, note, commentaire):
    if action == "livre":
        base.books.insert_one({"_id": x, "title": nom, "isbn": isbn, "authors": [auteur],
                               "categories": [genre], "tags": [], "copies": [], "queue": []}, session=s)
    elif action == "lecteur":
        if (base.members.find_one({"_id": m}, session=s) or base.activity_logs.find_one(
                {"action": "supprimer_lecteur", "description": f"Référence {m} · cible 0"}, session=s)):
            raise ValueError("Cet identifiant d’adhérent a déjà été utilisé.")
        base.members.insert_one({"_id": m, "name": nom, "suspended": False}, session=s)
    elif action in ("modifier_lecteur", "suspendre", "réactiver"):
        changement = {"name": nom} if action == "modifier_lecteur" else {"suspended": action == "suspendre"}
        exister(base.members.update_one({"_id": m}, {"$set": changement}, session=s).matched_count,
                "Adhérent inconnu.")
    elif action == "supprimer_lecteur":
        membre = verrouiller_lecteur(base, s, m)
        if (membre.get("favorites") or base.loans.find_one({"memberId": m}, session=s)
                or base.books.find_one({"queue.memberId": m}, session=s)
                or base.reviews.find_one({"memberId": m}, session=s)):
            raise ValueError("Suppression impossible : cet adhérent a un historique ou des données liées.")
        base.members.delete_one({"_id": m}, session=s)
    elif action == "payer":
        verrouiller_lecteur(base, s, m)
        exister(base.loans.update_many({"memberId": m, "paid": False}, {"$set": {"paid": True}},
                                      session=s).modified_count, "Aucune pénalité à régler.")
    else:
        gestion_livre_mongo(base, s, action, m, x, nom, isbn, auteur, genre, note, commentaire)


def gestion_livre_mongo(base, s, action, m, x, nom, isbn, auteur, genre, note, commentaire):
    # Avis et favoris écrivent aussi le livre avant de créer leur référence.
    livre = base.books.find_one_and_update({"_id": x}, {"$inc": {"version": 1}}, session=s)
    exister(livre, "Livre inconnu.")
    if action == "modifier_livre":
        base.books.update_one({"_id": x}, {"$set": {"title": nom, "isbn": isbn,
                              "authors": [auteur], "categories": [genre]}}, session=s)
    elif action == "supprimer_livre":
        if (livre["copies"] or livre["queue"] or base.loans.find_one({"bookId": x}, session=s)
                or base.reviews.find_one({"bookId": x}, session=s)
                or base.members.find_one({"favorites.bookId": x}, session=s)):
            raise ValueError("Suppression impossible : cet ouvrage a un historique ou des données liées.")
        base.books.delete_one({"_id": x}, session=s)
    elif action == "copie":
        if any(r["copyId"] is None for r in livre["queue"]):
            raise ValueError("File en attente.")
        if any(c["id"] == m for c in livre["copies"]):
            raise ValueError("Cet exemplaire existe déjà.")
        base.books.update_one({"_id": x}, {"$push": {"copies": {"id": m, "status": "libre"}}}, session=s)
    elif action == "supprimer_copie":
        if base.loans.find_one({"copyId": m}, session=s) or any(r["copyId"] == m for r in livre["queue"]):
            raise ValueError("Suppression impossible : cet exemplaire a un historique ou une réservation.")
        exister(base.books.update_one({"_id": x}, {"$pull": {"copies": {"id": m}}},
                                     session=s).modified_count, "Exemplaire inconnu.")
    else:
        membre = verrouiller_lecteur(base, s, m)
        if action == "avis":
            base.reviews.insert_one({"memberId": m, "bookId": x, "rating": note, "comment": commentaire}, session=s)
        elif action == "favori":
            if any(f["bookId"] == x for f in membre.get("favorites", [])):
                raise ValueError("Ce favori existe déjà.")
            base.members.update_one({"_id": m}, {"$push": {"favorites": {
                "bookId": x, "addedAt": datetime.now(timezone.utc)}}}, session=s)
        elif action == "defavori":
            exister(base.members.update_one({"_id": m}, {"$pull": {"favorites": {"bookId": x}}},
                                           session=s).modified_count, "Favori introuvable.")
