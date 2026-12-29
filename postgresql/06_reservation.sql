-- Après 03 : la seule copie de 201 est sortie ; la file est vide.
BEGIN;
SET LOCAL search_path = biblio, public;
SELECT 1 / (current_database() = 'm116_test_pg')::int AS base_de_test;
SELECT id FROM books WHERE id = 201 FOR UPDATE;
SELECT id FROM members WHERE id = 102 FOR UPDATE;
INSERT INTO reservations (book_id, member_id)
SELECT id, 102 FROM books WHERE id = 201
  AND NOT EXISTS (SELECT 1 FROM copies WHERE book_id = 201 AND status = 'libre');
COMMIT;
-- Attendu : une ligne pour 102, copy_id NULL (en attente).
SELECT book_id, member_id, copy_id FROM biblio.reservations
WHERE book_id = 201 ORDER BY id;
