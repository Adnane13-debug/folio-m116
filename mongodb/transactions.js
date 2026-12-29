// Opérations d'atelier. load() les rend disponibles dans mongosh ou Compass.
// La base reçue vient toujours de session.getDatabase().
function verifierBaseFolio() {
    if (db.getName() !== "m116_test_mongo") throw Error("Sélectionner m116_test_mongo.");
}

function transactionFolio(operation) {
    verifierBaseFolio();
    const session = db.getMongo().startSession();
    session.startTransaction();
    try {
        operation(session.getDatabase(db.getName()));
        session.commitTransaction();
    } catch (erreur) {
        session.abortTransaction();
        throw erreur;
    } finally {
        session.endSession();
    }
}

function verrouillerLecteur(base, lecteur) {
    // Même lecteur = même document modifié, même pour deux livres différents.
    const membre = base.members.findOneAndUpdate({_id: lecteur}, {$inc: {version: 1}});
    if (!membre) throw Error("Adhérent inconnu");
    return membre;
}

function livreDeCopie(base, copie) {
    const livre = base.books.findOne({"copies.id": copie});
    if (!livre) throw Error("Exemplaire inconnu");
    return livre;
}

function emprunterFolio(base, lecteur, copie, jour, remettre = true) {
    const livre = livreDeCopie(base, copie);
    const membre = verrouillerLecteur(base, lecteur);
    if (membre.suspended) throw Error("Adhérent suspendu");
    if (base.loans.findOne({memberId: lecteur, paid: false})) throw Error("Pénalité impayée");
    if (base.loans.countDocuments({memberId: lecteur, status: "actif"}) >= 3) {
        throw Error("Limite de trois prêts");
    }
    const etat = livre.copies.find(c => c.id === copie).status;
    let droit = {memberId: lecteur, copyId: copie};
    const peutRetirer = livre.queue.some(r => r.memberId === lecteur && r.copyId === copie);
    if (etat === "sorti" || (etat === "reserve" && !peutRetirer)) {
        throw Error("Exemplaire indisponible");
    }
    if (etat === "libre") {
        const attente = prochainFolio(base, livre);
        if (attente && attente.memberId !== lecteur) throw Error("Un lecteur en attente est prioritaire.");
        if (attente) droit = attente;
    }
    base.books.updateOne(
        {_id: livre._id, "copies.id": copie},
        {$set: {"copies.$.status": "sorti"}, $pull: {queue: droit}}
    );
    const due = new Date(jour);
    due.setUTCDate(due.getUTCDate() + 14);
    base.loans.insertOne({copyId: copie, memberId: lecteur, bookId: livre._id,
        start: jour, due, returned: null, status: "actif", amount: 0, paid: true,
        renewed: false, collectedAt: remettre ? jour : null});
}

function retournerFolio(base, lecteur, copie, jour) {
    const livre = livreDeCopie(base, copie);
    verrouillerLecteur(base, lecteur);
    const pret = base.loans.findOne({copyId: copie, memberId: lecteur, status: "actif"});
    if (!pret || pret.collectedAt === null || jour < pret.start) throw Error("Retour impossible");
    const retard = Math.max(0, (jour - pret.due) / 86400000);
    base.loans.updateOne({_id: pret._id}, {
        $set: {returned: jour, status: "clos", amount: retard * 2, paid: retard === 0}
    });
    attribuerFolio(base, livre, copie);
}

function prochainFolio(base, livre) {
    for (const r of livre.queue) {
        if (r.copyId !== null) continue;
        const membre = base.members.findOne({_id: r.memberId, suspended: false});
        if (!membre || base.loans.findOne({memberId: r.memberId, paid: false})) continue;
        if (base.loans.countDocuments({memberId: r.memberId, status: "actif"}) < 3) return r;
    }
    return null;
}

function attribuerFolio(base, livre, copie) {
    // Premier lecteur éligible : les autres gardent leur place dans le tableau.
    const attente = prochainFolio(base, livre);
    if (attente) {
        base.books.updateOne({_id: livre._id, queue: {$elemMatch: attente}},
            {$set: {"queue.$.copyId": copie}});
    }
    base.books.updateOne({_id: livre._id, "copies.id": copie},
        {$set: {"copies.$.status": attente ? "reserve" : "libre"}});
}

function reserverFolio(base, lecteur, ouvrage) {
    const livre = base.books.findOne({_id: ouvrage});
    if (!livre) throw Error("Ouvrage inconnu");
    verrouillerLecteur(base, lecteur);
    if (!livre.copies.length) throw Error("Aucun exemplaire enregistré.");
    if (livre.copies.some(c => c.status === "libre")) throw Error("Livre disponible");
    if (livre.queue.some(r => r.memberId === lecteur)) throw Error("Réservation déjà présente");
    base.books.updateOne({_id: ouvrage}, {$push: {queue: {memberId: lecteur, copyId: null}}});
}

function annulerFolio(base, lecteur, ouvrage) {
    const livre = base.books.findOne({_id: ouvrage});
    verrouillerLecteur(base, lecteur);
    const reservation = livre && livre.queue.find(r => r.memberId === lecteur);
    if (!reservation) throw Error("Réservation introuvable.");
    base.books.updateOne({_id: ouvrage}, {$pull: {queue: {memberId: lecteur}}});
    livre.queue = livre.queue.filter(r => r.memberId !== lecteur);
    if (reservation.copyId !== null) attribuerFolio(base, livre, reservation.copyId);
}

function confirmerRetraitFolio(base, lecteur, copie, jour) {
    const livre = livreDeCopie(base, copie);
    const membre = verrouillerLecteur(base, lecteur);
    const pret = base.loans.findOne({copyId: copie, memberId: lecteur, status: "actif"});
    if (!pret && livre.queue.some(r => r.memberId === lecteur && r.copyId === copie)) {
        return emprunterFolio(base, lecteur, copie, jour);
    }
    if (!pret || pret.collectedAt !== null || jour < pret.start) throw Error("Retrait impossible.");
    if (membre.suspended || base.loans.findOne({memberId: lecteur, paid: false})) throw Error("Compte bloqué.");
    const due = new Date(jour);
    due.setUTCDate(due.getUTCDate() + 14);
    base.loans.updateOne({_id: pret._id}, {$set: {collectedAt: jour, start: jour, due}});
}

function prolongerFolio(base, lecteur, copie, jour) {
    const livre = livreDeCopie(base, copie);
    const membre = verrouillerLecteur(base, lecteur);
    if (membre.suspended || base.loans.findOne({memberId: lecteur, paid: false})) throw Error("Compte bloqué.");
    base.books.updateOne({_id: livre._id}, {$inc: {version: 1}});
    if (livre.queue.some(r => r.memberId !== lecteur)) throw Error("Un autre membre attend.");
    const pret = base.loans.findOne({copyId: copie, memberId: lecteur, status: "actif"});
    if (!pret || pret.collectedAt === null || pret.renewed || jour < pret.start || jour > pret.due) {
        throw Error("Prolongation impossible.");
    }
    const due = new Date(pret.due);
    due.setUTCDate(due.getUTCDate() + 7);
    base.loans.updateOne({_id: pret._id}, {$set: {renewed: true, due}});
}
