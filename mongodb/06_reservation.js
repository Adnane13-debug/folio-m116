// Après 02 : aucune copie du livre 201 n'est libre.
if (typeof emprunterFolio !== "function") load("mongodb/transactions.js");
transactionFolio(base => reserverFolio(base, 101, 201));
transactionFolio(base => reserverFolio(base, 102, 201));
// Attendu : 101, puis 102, tous deux sans copie attribuée.
printjson(db.books.findOne({_id: 201}, {queue: 1}));
