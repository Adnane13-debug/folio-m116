// Sélectionner m116_test_mongo. Ne crée que dans une base neuve.
{
    if (db.getName() !== "m116_test_mongo") throw Error("Sélectionner m116_test_mongo.");
    if (db.getCollectionNames().length) throw Error("Une base vierge est nécessaire.");
    // Dans Compass, coller le JSON dans la variable schemasFolio au préalable.
    const schemas = typeof schemasFolio === "undefined"
        ? JSON.parse(fs.readFileSync("mongodb/schema.json", "utf8"))
        : schemasFolio;
    for (const [nom, validator] of Object.entries(schemas)) {
        db.createCollection(nom, {validator});
    }

    // Les contraintes d'unicité restent actives même sans index de recherche.
    db.books.createIndex({isbn: 1}, {unique: true});
    db.books.createIndex({"copies.id": 1}, {unique: true});
    db.reviews.createIndex({memberId: 1, bookId: 1}, {unique: true});
    db.loans.createIndex({copyId: 1}, {
        unique: true,
        partialFilterExpression: {status: "actif"}
    });
}
