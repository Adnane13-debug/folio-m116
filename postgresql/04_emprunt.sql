-- Après 03 : copie 101 libre, adhérent 101 éligible (cas nominal).
BEGIN;
SET LOCAL search_path = biblio, public;
SELECT 1 / (current_database() = 'm116_test_pg')::int AS base_de_test;
SELECT id FROM books WHERE id = 101 FOR UPDATE;
SELECT id FROM members WHERE id = 101 FOR UPDATE;
SELECT id, status FROM copies WHERE id = 101 FOR UPDATE;
INSERT INTO loans (copy_id, member_id, start_date, due_date, collected_at)
SELECT id, 101, DATE '2026-12-01', DATE '2026-12-15', DATE '2026-12-01'
FROM copies WHERE id = 101 AND status = 'libre';
UPDATE copies SET status = 'sorti' WHERE id = 101 AND status = 'libre';
COMMIT;
-- Attendu : sorti et 1 prêt actif.
SELECT status FROM biblio.copies WHERE id = 101;
SELECT * FROM biblio.loans WHERE copy_id = 101 AND returned IS NULL;
