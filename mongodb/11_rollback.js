// Après 02 : préparer le prêt de 601, puis provoquer une validation refusée.
if (typeof emprunterFolio !== "function") load("mongodb/transactions.js");
{
    verifierBaseFolio();
    const session = db.getMongo().startSession();
    const base = session.getDatabase(db.getName());
    session.startTransaction();
    try {
        emprunterFolio(base, 101, 601, ISODate("2026-12-01T00:00:00Z"));
        printjson(base.books.findOne({_id: 601}, {copies: 1}));
        base.reviews.insertOne({memberId: 101, bookId: 601, rating: 9});
        throw Error("Le validateur aurait dû refuser la note.");
    } catch (erreur) {
        if (erreur.code !== 121) throw erreur;
        print("Note invalide : annulation des écritures.");
    } finally {
        session.abortTransaction();
        session.endSession();
    }
    // Attendu : copie libre, zéro prêt, zéro avis.
    printjson(db.books.findOne({_id: 601}, {copies: 1}));
    printjson(db.loans.countDocuments({copyId: 601}));
    printjson(db.reviews.countDocuments({bookId: 601}));
}
