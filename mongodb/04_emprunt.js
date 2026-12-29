// Après 02 : 101 libre. Après COMMIT : 101 sorti, prêt actif pour 101.
if (typeof emprunterFolio !== "function") load("mongodb/transactions.js");
transactionFolio(base => emprunterFolio(base, 101, 101, ISODate("2026-12-01T00:00:00Z")));
printjson(db.loans.findOne({copyId: 101, status: "actif"}));
printjson(db.books.findOne({_id: 101}, {copies: 1}));
