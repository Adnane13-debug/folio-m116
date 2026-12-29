// Lectures pas à pas ; ces paramètres correspondent au petit jeu.
{
    const jour = ISODate("2026-12-23T00:00:00Z");
    // Catalogue par auteur et catégorie, avec projection des titres.
    printjson(db.books.find(
        {authors: "Camille Essai", categories: "Romans de démonstration"}, {title: 1}
    ).sort({_id: 1}).toArray());

    // Retards : filtrer en premier, trier, puis calculer le nombre de jours.
    printjson(db.loans.aggregate([
        {$match: {status: "actif", due: {$lt: jour},
            $or: [{collectedAt: {$exists: false}}, {collectedAt: {$ne: null}}]}},
        {$sort: {due: 1, _id: 1}},
        {$project: {copyId: 1, memberId: 1,
            jours: {$divide: [{$subtract: [jour, "$due"]}, 86400000]}}}
    ]).toArray());

    // Historique d'un adhérent, du prêt le plus récent au plus ancien.
    printjson(db.loans.find({memberId: 101}, {
        copyId: 1, start: 1, due: 1, returned: 1
    }).sort({start: -1, _id: -1}).toArray());
}
