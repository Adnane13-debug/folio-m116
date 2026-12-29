-- À exécuter dans une transaction (psql -1), après 01/02 ou après la phase 2.
SET LOCAL search_path = biblio, public;

ALTER TABLE loans ADD COLUMN renewed boolean NOT NULL DEFAULT false,
                  ADD COLUMN collected_at date;
-- Les prêts antérieurs ont déjà été remis selon l'ancien fonctionnement.
UPDATE loans SET collected_at = start_date;
-- Le CHECK initial n'était pas nommé ; PostgreSQL lui donnait "loans_check".
ALTER TABLE loans DROP CONSTRAINT IF EXISTS loans_dates, DROP CONSTRAINT IF EXISTS loans_check;
ALTER TABLE loans ADD CONSTRAINT loans_dates CHECK (
    due_date = start_date + CASE WHEN renewed THEN 21 ELSE 14 END
    AND (collected_at IS NULL OR collected_at = start_date)
    AND (NOT renewed OR collected_at IS NOT NULL)
    AND (returned IS NULL OR (collected_at IS NOT NULL AND returned >= start_date))
);

ALTER TABLE reviews ADD COLUMN comment text NOT NULL DEFAULT ''
    CHECK (char_length(comment) <= 1000);

CREATE TABLE favorites (
    member_id int REFERENCES members,
    book_id int REFERENCES books,
    added_at timestamptz NOT NULL DEFAULT current_timestamp,
    PRIMARY KEY (member_id, book_id)
);
CREATE INDEX favorites_livre ON favorites (book_id);

CREATE TABLE activity_logs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor text NOT NULL,
    action text NOT NULL,
    description text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT current_timestamp
);
