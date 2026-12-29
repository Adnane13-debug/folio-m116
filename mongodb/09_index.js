{
    if (db.getName() !== "m116_test_mongo") throw Error("Sélectionner m116_test_mongo.");
    // Index simples pour les recherches du catalogue.
    db.books.createIndex({title: 1});
    db.books.createIndex({categories: 1});
    // Égalité sur adhérent/état, puis tri par date et identifiant.
    db.loans.createIndex({memberId: 1, start: -1, _id: -1});
    db.loans.createIndex({status: 1, due: 1, _id: 1});

    for (const nom of ["books", "members", "loans", "reviews"]) {
        print(nom);
        printjson(db[nom].getIndexes());
    }
}
