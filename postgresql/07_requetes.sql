SET search_path = biblio, public;
-- Catalogue filtré
SELECT b.id,b.title FROM books b JOIN book_authors ba ON ba.book_id=b.id JOIN authors a ON a.id=ba.author_id JOIN categories g ON g.id=b.category_id WHERE a.name='Suzanne Collins' AND g.name='Ados' ORDER BY b.id;
-- Retards à la date de référence
SELECT id,member_id,copy_id,date '2026-12-23'-due_date FROM loans WHERE status='actif' AND collected_at IS NOT NULL AND due_date<date '2026-12-23' ORDER BY due_date,id;
-- Palmarès avec départage par identifiant
SELECT b.id,b.title,count(*) AS n FROM loans l JOIN copies c ON c.id=l.copy_id JOIN books b ON b.id=c.book_id GROUP BY b.id ORDER BY n DESC,b.id LIMIT 10;
-- Activité mensuelle
SELECT to_char(start_date,'YYYY-MM') AS mois,count(*) FROM loans GROUP BY mois ORDER BY mois;
-- Historique du lecteur
SELECT id,copy_id,start_date,due_date,returned FROM loans WHERE member_id=42 ORDER BY start_date DESC,id DESC;
-- Répartition par catégorie
SELECT g.name,count(*) FROM loans l JOIN copies c ON c.id=l.copy_id JOIN books b ON b.id=c.book_id JOIN categories g ON g.id=b.category_id GROUP BY g.name ORDER BY g.name COLLATE "C";
