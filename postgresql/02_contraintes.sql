SET search_path = biblio, public;

ALTER TABLE copies
    ADD CONSTRAINT copies_etat CHECK (status IN ('libre', 'sorti', 'reserve')),
    ADD CONSTRAINT copies_id_livre_unique UNIQUE (id, book_id);

ALTER TABLE loans ADD CONSTRAINT loans_dates
    CHECK (due_date = start_date + 14 AND returned >= start_date);

ALTER TABLE reservations
    ADD CONSTRAINT reservations_lecteur_livre UNIQUE (member_id, book_id),
    -- NULL = en attente ; sinon la copie doit appartenir à ce livre.
    ADD CONSTRAINT reservations_copie_livre_fk
        FOREIGN KEY (copy_id, book_id) REFERENCES copies (id, book_id);

-- Un même exemplaire peut avoir plusieurs anciens prêts, mais un seul actif.
CREATE UNIQUE INDEX actif_unique ON loans (copy_id) WHERE returned IS NULL;
