-- Sur m116_test_pg après 03 et 13. Données fictives ; exécuter une seule fois.
-- Les règles complètes (droits et éligibilité FIFO) sont expliquées dans le README.
BEGIN;
SET LOCAL search_path = biblio, public;
SELECT 1 / (current_database() = 'm116_test_pg')::int;

-- Gestion : modifier puis retirer seulement les données sans lien historique.
INSERT INTO members (id, name) VALUES (701, 'Adhérent d’essai'), (702, 'Compte provisoire');
UPDATE members SET name = 'Nouveau nom', suspended = true WHERE id = 702;
UPDATE members SET suspended = false WHERE id = 702;
DELETE FROM members WHERE id = 702;
INSERT INTO books (id, isbn, title, category_id, tags)
SELECT 701, 'DEMO-701', 'Atlas de démonstration', id, ARRAY['demo']
FROM categories WHERE name = 'Romans de démonstration';
INSERT INTO book_authors SELECT 701, id FROM authors WHERE name = 'Camille Essai';
UPDATE books SET title = 'Atlas du Maroc' WHERE id = 701;
INSERT INTO copies (id, book_id) VALUES (701, 701), (702, 701);
DELETE FROM copies WHERE id = 702;
INSERT INTO books (id, isbn, title, category_id, tags)
SELECT 702, 'DEMO-702', 'Retiré du catalogue', category_id, tags FROM books WHERE id = 701;
DELETE FROM books WHERE id = 702;

INSERT INTO favorites (member_id, book_id) VALUES (701, 701) ON CONFLICT DO NOTHING;
INSERT INTO reviews (member_id, book_id, rating, comment) VALUES (701, 701, 4, 'Utile.');
SELECT b.title, a.name, g.name FROM books b JOIN categories g ON g.id = b.category_id
JOIN book_authors ba ON ba.book_id = b.id JOIN authors a ON a.id = ba.author_id
WHERE b.title ILIKE '%maroc%' AND g.name = 'Romans de démonstration'
  AND EXISTS (SELECT 1 FROM copies c WHERE c.book_id = b.id AND c.status = 'libre');
DELETE FROM favorites WHERE member_id = 701 AND book_id = 701;
COMMIT;

-- Demande sur une copie libre : la copie sort du rayon ; aucun retrait n'est validé.
BEGIN;
SELECT 1 / (current_database() = 'm116_test_pg')::int;
SET LOCAL search_path = biblio, public;
SELECT id FROM books WHERE id = 701 FOR UPDATE;
SELECT id FROM members WHERE id = 701 FOR UPDATE;
SELECT id FROM copies WHERE id = 701 FOR UPDATE;
INSERT INTO loans (copy_id, member_id, start_date, due_date)
VALUES (701, 701, DATE '2026-12-01', DATE '2026-12-15');
UPDATE copies SET status = 'sorti' WHERE id = 701;
INSERT INTO activity_logs (actor, action, description) VALUES ('lecteur:701','demander','Copie 701');
COMMIT;

-- Remise physique au comptoir, puis prolongation pour ce prêt éligible.
BEGIN;
SELECT 1 / (current_database() = 'm116_test_pg')::int;
SET LOCAL search_path = biblio, public;
SELECT id FROM books WHERE id = 701 FOR UPDATE;
SELECT id FROM members WHERE id = 701 FOR UPDATE;
SELECT id FROM copies WHERE id = 701 FOR UPDATE;
UPDATE loans SET collected_at = DATE '2026-12-02', start_date = DATE '2026-12-02',
    due_date = DATE '2026-12-16'
WHERE copy_id = 701 AND member_id = 701 AND returned IS NULL AND collected_at IS NULL;
INSERT INTO activity_logs (actor, action, description) VALUES ('admin','retirer','Copie 701');
UPDATE loans SET renewed = true, due_date = due_date + 7
WHERE copy_id = 701 AND member_id = 701 AND NOT renewed AND returned IS NULL
  AND collected_at IS NOT NULL AND DATE '2026-12-03' BETWEEN start_date AND due_date
  AND NOT EXISTS (SELECT 1 FROM reservations WHERE book_id = 701 AND member_id <> 701);
INSERT INTO activity_logs (actor, action, description) VALUES ('lecteur:701','prolonger','Copie 701');
COMMIT;

-- Retour tardif au 26 : 3 jours, soit 6 MAD. 101 puis 102 attendent la copie.
BEGIN;
SELECT 1 / (current_database() = 'm116_test_pg')::int;
SET LOCAL search_path = biblio, public;
SELECT id FROM books WHERE id = 701 FOR UPDATE;
SELECT id FROM members WHERE id IN (101, 102, 701) ORDER BY id FOR UPDATE;
SELECT id FROM copies WHERE id = 701 FOR UPDATE;
INSERT INTO reservations (book_id, member_id) VALUES (701,101), (701,102);
WITH ferme AS (
    UPDATE loans SET returned = DATE '2026-12-26'
    WHERE copy_id = 701 AND member_id = 701 AND returned IS NULL
    RETURNING id, due_date
)
INSERT INTO penalties (loan_id, amount)
SELECT id, (DATE '2026-12-26' - due_date) * 2 FROM ferme;
UPDATE reservations SET copy_id = 701 WHERE id = (
    SELECT id FROM reservations WHERE book_id = 701 ORDER BY id LIMIT 1
);
UPDATE copies SET status = 'reserve' WHERE id = 701;

-- Annulation de la réservation attribuée : transférer au prochain lecteur éligible.
DELETE FROM reservations WHERE book_id = 701 AND member_id = 101 AND copy_id = 701;
UPDATE reservations SET copy_id = 701 WHERE id = (
    SELECT id FROM reservations WHERE book_id = 701 AND copy_id IS NULL ORDER BY id LIMIT 1
);
UPDATE penalties p SET paid = true FROM loans l
WHERE p.loan_id = l.id AND l.member_id = 701;
INSERT INTO activity_logs (actor, action, description)
VALUES ('admin','retour','Copie 701'), ('lecteur:101','annuler','Copie 701'),
       ('lecteur:701','payer','Simulation, sans débit');
COMMIT;

-- Attendu : échéance 23/12, pénalité de 6 MAD soldée, copie affectée au lecteur 102.
SELECT l.copy_id, l.collected_at, l.due_date, l.renewed, p.amount, p.paid
FROM biblio.loans l JOIN biblio.penalties p ON p.loan_id = l.id WHERE l.copy_id = 701;
SELECT member_id, copy_id FROM biblio.reservations WHERE book_id = 701;
SELECT actor, action, description FROM biblio.activity_logs ORDER BY id;
