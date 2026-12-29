// Migration non destructive. Ne pas exécuter sur m116 sans accord.
{
    if (!["m116_test_mongo", "m116"].includes(db.getName())) {
        throw Error("Sélectionner la base Folio prévue.");
    }
    const schemas = typeof schemasFolio === "undefined"
        ? JSON.parse(fs.readFileSync("mongodb/schema.json", "utf8"))
        : schemasFolio;
    const noms = db.getCollectionNames();
    for (const nom of ["books", "members", "loans", "reviews"]) {
        if (!noms.includes(nom)) throw Error("Collections Folio absentes.");
    }
    for (const [nom, validator] of Object.entries(schemas)) {
        if (noms.includes(nom)) {
            const resultat = db.runCommand({collMod: nom, validator});
            if (!resultat.ok) throw Error("Migration interrompue sur " + nom);
        } else {
            db.createCollection(nom, {validator});
        }
    }
    // Pas de mise à jour des historiques. Un champ absent conserve le sens ancien.
}
