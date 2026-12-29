-- COMMIT : voir 04 (prêt et exemplaire validés ensemble).
-- ROLLBACK : après 05, jouer le bloc jusqu'à l'erreur, puis lancer ROLLBACK séparément.
BEGIN;
SET LOCAL search_path = biblio, public;
SELECT 1 / (current_database() = 'm116_test_pg')::int AS base_de_test;
SELECT id FROM books WHERE id = 101 FOR UPDATE;
SELECT id FROM members WHERE id IN (101, 102) ORDER BY id FOR UPDATE;
SELECT id, status FROM copies WHERE id = 101 FOR UPDATE;
INSERT INTO loans (copy_id, member_id, start_date, due_date, collected_at)
VALUES (101, 101, DATE '2026-12-20', DATE '2027-01-03', DATE '2026-12-20');
UPDATE copies SET status = 'sorti' WHERE id = 101;
-- Erreur volontaire : actif_unique refuse un deuxième prêt actif.
INSERT INTO loans (copy_id, member_id, start_date, due_date, collected_at)
VALUES (101, 102, DATE '2026-12-20', DATE '2027-01-03', DATE '2026-12-20');

ROLLBACK;
-- Attendu : copie libre, zéro prêt actif, historique 04/05 intact.
SELECT status FROM biblio.copies WHERE id = 101;
SELECT count(*) AS actifs FROM biblio.loans WHERE copy_id = 101 AND returned IS NULL;
