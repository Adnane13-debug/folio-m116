{
    // Top 10 : compter, classer, limiter le résultat puis chercher les titres.
    printjson(db.loans.aggregate([
        {$group: {_id: "$bookId", total: {$sum: 1}}},
        {$sort: {total: -1, _id: 1}},
        {$limit: 10},
        {$lookup: {from: "books", localField: "_id", foreignField: "_id", as: "livre"}},
        {$unwind: "$livre"},
        {$project: {title: "$livre.title", total: 1}}
    ]).toArray());

    // Par mois : construire une clé année-mois puis compter les prêts.
    printjson(db.loans.aggregate([
        {$project: {mois: {$dateToString: {date: "$start", format: "%Y-%m"}}}},
        {$group: {_id: "$mois", total: {$sum: 1}}},
        {$sort: {_id: 1}}
    ]).toArray());

    // Par catégorie : compter par livre, relier au catalogue puis additionner.
    printjson(db.loans.aggregate([
        {$group: {_id: "$bookId", total: {$sum: 1}}},
        {$lookup: {from: "books", localField: "_id", foreignField: "_id", as: "livre"}},
        {$unwind: "$livre"},
        {$unwind: "$livre.categories"},
        {$group: {_id: "$livre.categories", total: {$sum: "$total"}}},
        {$sort: {_id: 1}}
    ]).toArray());
}
