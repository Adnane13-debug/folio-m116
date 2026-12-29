// Petit jeu de démonstration. Le catalogue réel n'est pas modifié.
{
    if (db.getName() !== "m116_test_mongo") throw Error("Sélectionner m116_test_mongo.");
    for (const nom of ["books", "members", "loans", "reviews"]) {
        if (!db.getCollectionNames().includes(nom) || db[nom].findOne()) {
            throw Error("Exécuter 01 sur une base vierge avant 02.");
        }
    }
    const livres = [
        [101, "Le prêt", [{id: 101, status: "libre"}]],
        [201, "La file", [{id: 201, status: "sorti"}, {id: 202, status: "sorti"}]],
        [301, "Deux lecteurs", [{id: 301, status: "libre"}]],
        [401, "Premier choix", [{id: 401, status: "libre"}]],
        [402, "Second choix", [{id: 402, status: "libre"}]],
        [501, "Prêts existants", [{id: 501, status: "sorti"}, {id: 502, status: "sorti"}]],
        [601, "Le rollback", [{id: 601, status: "libre"}]]
    ];
    db.books.insertMany(livres.map(([id, title, copies]) => ({
        _id: id, isbn: "DEMO-" + id, title, copies, queue: [],
        authors: ["Camille Essai"], categories: ["Romans de démonstration"], tags: ["demo"]
    })));
    db.members.insertMany([
        {_id: 101, name: "Amina", suspended: false},
        {_id: 102, name: "Yanis", suspended: false},
        {_id: 103, name: "Nora", suspended: false},
        {_id: 104, name: "Adam", suspended: false},
        {_id: 105, name: "Lina", suspended: false}
    ]);
    const prets = [[201, 201, 103], [202, 201, 104], [501, 501, 105], [502, 501, 105]];
    db.loans.insertMany(prets.map(([copyId, bookId, memberId]) => ({
        copyId, bookId, memberId, start: ISODate("2026-12-01T00:00:00Z"),
        due: ISODate("2026-12-15T00:00:00Z"), returned: null,
        status: "actif", amount: 0, paid: true
    })));
    db.reviews.insertOne({memberId: 103, bookId: 201, rating: 4});
}
