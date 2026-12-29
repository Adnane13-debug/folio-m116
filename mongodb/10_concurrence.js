// Charger dans DEUX shells connectés à m116_test_mongo après 02.
// A : commencerFolio(101, 301). B : tenterFolio(102, 301).
// B reçoit un conflit ; A : finirFolio(). B : tenterFolio(102, 301).
// B reçoit « Exemplaire indisponible » après relecture du changement validé.
// Variante même adhérent : A (105, 401), B (105, 402). Après COMMIT,
// B atteint la limite de trois prêts, même si sa copie est encore libre.
if (typeof emprunterFolio !== "function") load("mongodb/transactions.js");
var sessionFolio;

function commencerFolio(lecteur, copie) {
    verifierBaseFolio();
    sessionFolio = db.getMongo().startSession();
    sessionFolio.startTransaction();
    try {
        emprunterFolio(sessionFolio.getDatabase(db.getName()), lecteur, copie,
            ISODate("2026-12-01T00:00:00Z"));
        print("Écritures préparées, transaction encore ouverte.");
    } catch (erreur) {
        finirFolio(false);
        throw erreur;
    }
}

function finirFolio(valider = true) {
    try {
        if (valider) sessionFolio.commitTransaction();
        else sessionFolio.abortTransaction();
    } finally {
        sessionFolio.endSession();
    }
}

function tenterFolio(lecteur, copie) {
    transactionFolio(base => emprunterFolio(base, lecteur, copie,
        ISODate("2026-12-01T00:00:00Z")));
}
