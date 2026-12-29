-- Deux fenêtres Query Tool sur m116_test_pg, après 03. Sélectionner chaque bloc.
-- A1 : exécuter puis garder la transaction ouverte. La copie 301 est libre.
BEGIN ISOLATION LEVEL READ COMMITTED;
SET LOCAL search_path = biblio, public;
SELECT 1 / (current_database() = 'm116_test_pg')::int AS base_de_test;
SELECT id FROM books WHERE id = 301 FOR UPDATE;
SELECT id FROM members WHERE id = 101 FOR UPDATE;
SELECT id, status FROM copies WHERE id = 301 FOR UPDATE;
INSERT INTO loans (copy_id, member_id, start_date, due_date, collected_at)
SELECT id, 101, DATE '2026-12-01', DATE '2026-12-15', DATE '2026-12-01'
FROM copies WHERE id = 301 AND status = 'libre';
UPDATE copies SET status = 'sorti' WHERE id = 301 AND status = 'libre';

-- B1 : exécuter dans l'autre fenêtre ; B attend sur le verrou du livre.
BEGIN ISOLATION LEVEL READ COMMITTED;
SET LOCAL search_path = biblio, public;
SELECT 1 / (current_database() = 'm116_test_pg')::int AS base_de_test;
SELECT id FROM books WHERE id = 301 FOR UPDATE;
SELECT id FROM members WHERE id = 102 FOR UPDATE;
SELECT id, status FROM copies WHERE id = 301 FOR UPDATE;
INSERT INTO loans (copy_id, member_id, start_date, due_date, collected_at)
SELECT id, 102, DATE '2026-12-01', DATE '2026-12-15', DATE '2026-12-01'
FROM copies WHERE id = 301 AND status = 'libre';

-- A2 : valider dans A ; B reprend, voit « sorti » et n'insère rien.
COMMIT;

-- B2 : annuler dans B et vérifier : seul l'adhérent 101 a un prêt actif.
ROLLBACK;
SELECT member_id, status FROM biblio.loans WHERE copy_id = 301 AND returned IS NULL;
