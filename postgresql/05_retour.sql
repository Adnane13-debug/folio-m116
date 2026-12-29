-- Après 04 : copie 101 sortie. Retour à temps et sans file.
BEGIN;
SET LOCAL search_path = biblio, public;
SELECT 1 / (current_database() = 'm116_test_pg')::int AS base_de_test;
SELECT id FROM books WHERE id = 101 FOR UPDATE;
SELECT id FROM members WHERE id = 101 FOR UPDATE;
SELECT id, status FROM copies WHERE id = 101 FOR UPDATE;
-- RETURNING relie la libération de la copie à la clôture effective du prêt.
WITH pret_clos AS (
    UPDATE loans SET returned = DATE '2026-12-10'
    WHERE copy_id = 101 AND member_id = 101 AND returned IS NULL
      AND DATE '2026-12-10' BETWEEN start_date AND due_date
      AND NOT EXISTS (SELECT 1 FROM reservations WHERE book_id = 101)
    RETURNING copy_id
)
UPDATE copies SET status = 'libre' WHERE id IN (SELECT copy_id FROM pret_clos);
COMMIT;
-- Attendu : copie libre, prêt clos, montant NULL (pas de pénalité).
SELECT c.status AS exemplaire, l.status AS pret, l.returned, p.amount
FROM biblio.copies c JOIN biblio.loans l ON l.copy_id = c.id
LEFT JOIN biblio.penalties p ON p.loan_id = l.id WHERE c.id = 101;
