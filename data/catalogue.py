"""Conversion hors ligne des trois fichiers de goodbooks-10k, sous CC BY-SA 4.0."""
import csv,sys
from pathlib import Path
from collections import Counter
FAMILLES={
"Imaginaire":{"Fantasy":"fantasy","Science-fiction":"science-fiction sci-fi","Dystopie":"dystopian dystopia","Fantastique":"paranormal supernatural","Horreur":"horror"},
"Romans":{"Romance":"romance","Classiques":"classics classic","Historique":"historical-fiction","Littérature":"literary-fiction contemporary-fiction","Aventure":"adventure"},
"Polar":{"Thriller":"thriller suspense","Enquêtes":"mystery crime detective"},
"Jeunesse & BD":{"Jeunesse":"childrens children middle-grade","Ados":"young-adult ya","BD & mangas":"graphic-novels manga comics"},
"Savoirs":{"Sciences":"science mathematics physics","Histoire":"history","Philosophie":"philosophy","Psychologie":"psychology","Économie":"business economics","Société":"politics sociology","Spiritualité":"religion spirituality","Essais":"non-fiction nonfiction"},
"Vie & culture":{"Biographies":"biography memoir autobiography","Poésie":"poetry","Arts":"art music","Vie pratique":"self-help cooking cookbooks","Voyage":"travel"}}
CHEMIN=Path(__file__).with_name("catalogue.csv")
def lire(f):
    with open(f,encoding="utf-8-sig",newline="") as flux:
        yield from csv.DictReader(flux)
def construire(dossier):
    familles={s:(f,g) for f,genres in FAMILLES.items() for g,tags in genres.items() for s in tags.split()}
    tags={r['tag_id']:familles[r['tag_name']] for r in lire(dossier/'tags.csv') if r['tag_name'] in familles}
    classement={}
    for r in lire(dossier/'book_tags.csv'):
        if r['tag_id'] in tags and int(r['count'])>0:
            classement.setdefault(r['goodreads_book_id'],Counter())[tags[r['tag_id']]]+=int(r['count'])
    vus=set()
    with CHEMIN.open("w",encoding="utf8",newline="") as flux:
        w=csv.writer(flux)
        w.writerow("id,titre,auteurs,code,famille,genre,annee,image,source".split(","))
        for r in lire(dossier/"books.csv"):
            ref=r["goodreads_book_id"]
            f,g=classement[ref].most_common(1)[0][0] if ref in classement else ("Autres","À découvrir")
            code=str(int(float(r['isbn13'] or 0)))
            court=r["isbn"].upper().zfill(10)
            if r["isbn"] and len(court)==10 and court[:9].isdigit() and court[-1] in "0123456789X" and sum((10-i)*(10 if c=="X" else int(c)) for i,c in enumerate(court))%11==0:
                prefixe="978"+court[:9]
                code=prefixe+str(-sum(int(x)*(1+2*(i%2)) for i,x in enumerate(prefixe))%10)
            if len(code)!=13 or code in vus or not code.startswith(("978","979")) or sum(int(x)*(1+2*(i%2)) for i,x in enumerate(code))%10:
                code="LOC-"+r["book_id"]
            vus.add(code)
            lien=r['image_url'] if r['image_url'].startswith("https://images.gr-assets.com/") else ""
            w.writerow([r["book_id"],r["title"],r["authors"],code,f,g,r["original_publication_year"].split(".")[0],lien,ref])
def tables():
    lignes=list(lire(CHEMIN))
    auteurs={a:i+1 for i,a in enumerate(sorted({a.strip() for r in lignes for a in r["auteurs"].split(",") if a.strip()}))}
    genres={g:i+1 for i,g in enumerate(sorted({r["genre"] for r in lignes}))}
    yield "authors",[(i,a) for a,i in auteurs.items()]
    yield "categories",[(i,g) for g,i in genres.items()]
    yield "books",[(int(r["id"]),r["code"],r["titre"],genres[r["genre"]],[r["famille"],r["genre"]]) for r in lignes]
    yield "book_authors",[(int(r["id"]),auteurs[a]) for r in lignes for a in sorted(set(s.strip() for s in r["auteurs"].split(",") if s.strip()))]
if __name__=="__main__": construire(Path(sys.argv[1]))
