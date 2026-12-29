// À exécuter avant et après 09. Adapter le titre au jeu étudié.
{
    printjson(db.books.find({title: /^Le prêt/}, {title: 1}).explain("executionStats"));
    printjson(db.loans.find(
        {status: "actif", due: {$lt: ISODate("2026-12-23T00:00:00Z")},
            $or: [{collectedAt: {$exists: false}}, {collectedAt: {$ne: null}}]},
        {memberId: 1, copyId: 1, due: 1}
    ).sort({due: 1, _id: 1}).explain("executionStats"));
}
