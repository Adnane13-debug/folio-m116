// À jouer après 01 ou 02. Les exemples sont annulés pour garder le jeu initial.
{
    if (db.getName() !== "m116_test_mongo") throw Error("Sélectionner m116_test_mongo.");
    const session = db.getMongo().startSession();
    const base = session.getDatabase(db.getName());
    session.startTransaction();
    try {
        // Livres : créer, lire et corriger une notice.
        base.books.insertOne({_id: -1, isbn: "CRUD-1", title: "Atlas", authors: ["Camille"],
            categories: ["Documentaire"], tags: [], copies: [], queue: []});
        printjson(base.books.findOne({_id: -1}, {title: 1, _id: 0}));
        base.books.updateOne({_id: -1}, {$set: {title: "Atlas du Maroc"}});

        // Adhérents : filtre logique, comparaison et projection du nom seul.
        base.members.insertMany([
            {_id: -1, name: "Lina", suspended: false},
            {_id: -2, name: "Adam", suspended: false}
        ]);
        printjson(base.members.find(
            {$and: [{_id: {$lt: 0}}, {suspended: false}]}, {_id: 0, name: 1}
        ).toArray());
        base.members.updateMany({_id: {$in: [-1, -2]}}, {$set: {suspended: true}});

        // Avis : créer, afficher et modifier avant de supprimer.
        base.reviews.insertOne({bookId: -1, memberId: -1, rating: 4});
        printjson(base.reviews.find({bookId: -1, rating: {$gte: 4}}, {_id: 0, rating: 1}).toArray());
        base.reviews.updateOne({bookId: -1, memberId: -1}, {$set: {rating: 5}});
        base.reviews.deleteOne({bookId: -1, memberId: -1});
        base.members.deleteOne({_id: -1});
        base.books.deleteOne({_id: -1});
    } finally {
        session.abortTransaction();
        session.endSession();
    }
}
