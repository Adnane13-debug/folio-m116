SET search_path=biblio,public;
EXPLAIN SELECT id,title FROM books WHERE title ILIKE 'Harry Potter%';
EXPLAIN ANALYZE SELECT id,title FROM books WHERE title ILIKE 'Harry Potter%';
EXPLAIN SELECT id,member_id,copy_id,due_date FROM loans WHERE status='actif' AND collected_at IS NOT NULL AND due_date<DATE '2026-12-23' ORDER BY due_date,id;
EXPLAIN ANALYZE SELECT id,member_id,copy_id,due_date FROM loans WHERE status='actif' AND collected_at IS NOT NULL AND due_date<DATE '2026-12-23' ORDER BY due_date,id;
