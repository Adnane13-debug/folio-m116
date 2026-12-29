// Démonstration sur m116_test_mongo, après 02. Ne pas rejouer sur le même jeu.
if (typeof emprunterFolio !== "function") load("mongodb/transactions.js");
{
    verifierBaseFolio();
    const log = (base, actor, action) => base.activity_logs.insertOne(
        {actor, action, description: "Copie 701", createdAt: new Date()});
    transactionFolio(base => {
        base.members.insertMany([{_id: 701, name: "Adhérent d’essai", suspended: false},
            {_id: 702, name: "Compte provisoire", suspended: false}]);
        base.members.updateOne({_id: 702}, {$set: {name: "Nouveau nom", suspended: true}});
        base.members.updateOne({_id: 702}, {$set: {suspended: false}});
        // 702 est neuf, sans prêt, réservation, avis ni favori.
        base.members.deleteOne({_id: 702});
        const ouvrage = {authors: ["Camille Essai"], categories: ["Romans de démonstration"],
            tags: ["demo"], copies: [], queue: []};
        base.books.insertOne({...ouvrage, _id: 702, isbn: "DEMO-702", title: "Retiré du catalogue"});
        base.books.deleteOne({_id: 702});
        base.books.insertOne({...ouvrage, _id: 701, isbn: "DEMO-701", title: "Atlas de démonstration"});
        base.books.updateOne({_id: 701}, {$set: {title: "Atlas du Maroc"},
            $push: {copies: {$each: [{id: 701, status: "libre"}, {id: 702, status: "libre"}]}}});
        base.books.updateOne({_id: 701}, {$pull: {copies: {id: 702}}});
        printjson(base.books.find({title: /maroc/i, categories: "Romans de démonstration",
            "copies.status": "libre"}, {title: 1}).toArray());
        // Le filtre rend l'ajout unique, même si la commande est rejouée.
        base.members.updateOne({_id: 701, "favorites.bookId": {$ne: 701}},
            {$push: {favorites: {bookId: 701, addedAt: new Date()}}});
        base.members.updateOne({_id: 701}, {$pull: {favorites: {bookId: 701}}});
        base.reviews.insertOne({memberId: 701, bookId: 701, rating: 4, comment: "Utile."});
        log(base, "admin", "livre");
    });
    transactionFolio(base => {
        emprunterFolio(base, 701, 701, ISODate("2026-12-01T00:00:00Z"), false);
        log(base, "lecteur:701", "demander");
    });
    transactionFolio(base => {
        confirmerRetraitFolio(base, 701, 701, ISODate("2026-12-02T00:00:00Z"));
        log(base, "admin", "retirer");
    });
    transactionFolio(base => {
        prolongerFolio(base, 701, 701, ISODate("2026-12-03T00:00:00Z"));
        log(base, "lecteur:701", "prolonger");
    });
    transactionFolio(base => reserverFolio(base, 101, 701));
    transactionFolio(base => reserverFolio(base, 102, 701));
    transactionFolio(base => {
        retournerFolio(base, 701, 701, ISODate("2026-12-26T00:00:00Z"));
        log(base, "admin", "retour");
    });
    transactionFolio(base => {
        annulerFolio(base, 101, 701);
        log(base, "lecteur:101", "annuler");
    });
    transactionFolio(base => {
        verrouillerLecteur(base, 701);
        base.loans.updateMany({memberId: 701, paid: false}, {$set: {paid: true}});
        log(base, "lecteur:701", "payer");
    });
    // Attendu : échéance 23/12, 6 MAD soldés, copie attribuée au lecteur 102.
    printjson(db.loans.findOne({copyId: 701}));
    printjson(db.books.findOne({_id: 701}, {queue: 1}));
    printjson(db.activity_logs.find().sort({createdAt: -1}).toArray());
}
