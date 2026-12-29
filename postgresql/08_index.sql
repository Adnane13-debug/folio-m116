SET search_path = biblio, public;
CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA public;
-- GIN trigrammes pour la recherche ILIKE sur le titre.
CREATE INDEX titre ON books USING gin(title gin_trgm_ops);
-- Le lecteur et l'état viennent en premier car ils sont filtrés par égalité.
CREATE INDEX historique ON loans(member_id,start_date DESC,id DESC);
CREATE INDEX retards ON loans(status,due_date,id);
CREATE INDEX exemplaires_livre ON copies(book_id);
