// Après 04 et 06 : retour à temps de 101, puis retour tardif de 201.
if (typeof emprunterFolio !== "function") load("mongodb/transactions.js");
transactionFolio(base => retournerFolio(base, 101, 101, ISODate("2026-12-10T00:00:00Z")));
transactionFolio(base => retournerFolio(base, 103, 201, ISODate("2026-12-18T00:00:00Z")));
// Attendu : 101 libre ; 201 réservé pour 101 ; 102 attend ; pénalité 6 MAD.
printjson(db.books.find({_id: {$in: [101, 201]}}, {copies: 1, queue: 1}).toArray());
printjson(db.loans.findOne({copyId: 201, status: "clos"}, {amount: 1, paid: 1}));
