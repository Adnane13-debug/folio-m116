-- Petit jeu fictif indépendant du catalogue réel, réservé à m116_test_pg.
-- Les copies 101, 201 et 301 servent respectivement au prêt/retour, à la
-- réservation et à la concurrence. Le premier prêt de 201 existe déjà.
BEGIN;
SET LOCAL search_path = biblio, public;
SELECT 1 / (current_database() = 'm116_test_pg')::int AS base_de_test;

INSERT INTO authors (name) VALUES ('Camille Essai');
INSERT INTO categories (name) VALUES ('Romans de démonstration');
INSERT INTO books (id, isbn, title, category_id, tags)
SELECT v.id, v.isbn, v.title, c.id, ARRAY['demo']
FROM (VALUES (101, 'DEMO-101', 'Le prêt'), (201, 'DEMO-201', 'La file'),
             (301, 'DEMO-301', 'Deux lecteurs')) AS v(id, isbn, title)
CROSS JOIN categories c WHERE c.name = 'Romans de démonstration';
INSERT INTO book_authors (book_id, author_id)
SELECT b.id, a.id FROM books b CROSS JOIN authors a
WHERE b.id IN (101, 201, 301) AND a.name = 'Camille Essai';
INSERT INTO copies (id, book_id, status)
VALUES (101, 101, 'libre'), (201, 201, 'sorti'), (301, 301, 'libre');
INSERT INTO members (id, name) VALUES (101, 'Amina'), (102, 'Yanis'), (103, 'Nora');
INSERT INTO loans (copy_id, member_id, start_date, due_date)
VALUES (201, 103, DATE '2026-12-01', DATE '2026-12-15');
COMMIT;
