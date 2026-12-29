"""Exécuter à la racine après le cycle. Les rapports lisent les mesures locales."""
import csv,json,subprocess
from pathlib import Path
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Cm,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
B=Path("benchmarks/archives/decembre23")
D=Path("docs/archives")
D.mkdir(exist_ok=True)
def lire(n): return json.loads((B/(n+".json")).read_text())
mesures=list(csv.reader((B/"resume.csv").open()))[1:]
fig,axes=plt.subplots(2,2,figsize=(10,5.8),layout="constrained")
for ax,n in zip(axes.flat,["Insertion par lot","Recherche par préfixe","Historique","Activité mensuelle"]):
    i=list(axes.flat).index(ax)
    for k,c in enumerate(["#143856","#008778"]):
        valeurs=[float(mesures[2*i+j+8*k][3]) for j in [0,1]]
        bars=ax.barh([1-.34*k,0-.34*k],valeurs,.31,color=c,label=["Avant","Après"][k])
        ax.bar_label(bars,fmt="%.2f",padding=4)
    ax.set_yticks([.83,-.17],["PostgreSQL","MongoDB"])
    ax.set_title(n+"  ·  ms",loc="left",fontweight="bold")
    ax.spines[:].set_visible(False)
    ax.margins(x=.25,y=.2)
    ax.tick_params(length=0)
fig.legend(*axes[0,0].get_legend_handles_labels(),loc="outside lower center",ncol=2,frameon=False)
fig.savefig(B/"medianes.png",dpi=180)
subprocess.run(["dot","-Tpng","-Gdpi=180","docs/modele.dot","-o","docs/modele.png"],check=True)
bleu="143856"
vert="00776D"
def style(r,c=bleu,t=10,b=False):
    r.font.name="Calibri"
    r.font.size=Pt(t)
    r.font.color.rgb=RGBColor.from_string(c)
    r.bold=b
def para(s):
    p=d.add_paragraph()
    style(p.add_run(s),t=11)
    p.paragraph_format.space_after=Pt(7)
def titre(s):
    p=d.add_heading(level=2)
    p.paragraph_format.space_before=Pt(8)
    style(p.add_run(s),vert,14,True)
def page(s):
    p=d.add_heading(level=1)
    p.paragraph_format.page_break_before=True
    style(p.add_run(s),bleu,22,True)
def table(entete,lignes,largeurs=None,t=10):
    tab=d.add_table(rows=0,cols=len(entete))
    if largeurs:
        tab.autofit=False
        for col,w in zip(tab.columns,largeurs): col.width=Cm(w)
    for i,ligne in enumerate([entete]+lignes):
        row=tab.add_row()
        for j,(cell,v) in enumerate(zip(row.cells,ligne)):
            if largeurs: cell.width=Cm(largeurs[j])
            bg=OxmlElement("w:shd")
            bg.set(qn("w:fill"),bleu if not i else ("EDF4F7" if i%2 else "F8FAFB"))
            cell._tc.get_or_add_tcPr().append(bg)
            p=cell.paragraphs[0]
            p.paragraph_format.space_after=Pt(3)
            p.paragraph_format.space_before=Pt(3)
            style(p.add_run(str(v)),"FFFFFF" if not i else bleu,t,i==0)
def ouvrir(n,s):
    global d
    d=Document()
    section=d.sections[0]
    section.page_height=Cm(29.7)
    section.page_width=Cm(21)
    section.left_margin=section.right_margin=Cm(2)
    section.top_margin=section.bottom_margin=Cm(2.1)
    style(section.header.paragraphs[0].add_run("USMS    /    EST KHÉNIFRA                                        M116     •     BACHELOR IA     /     2026–2027"),vert,9,True)
    p=section.footer.paragraphs[0]
    style(p.add_run("PROJET 07     /     "+n.upper()+"                                          BIBLIOTHÈQUE     •     "),vert,9,True)
    f=OxmlElement("w:fldSimple")
    f.set(qn("w:instr"),"PAGE")
    p._p.append(f)
    p=d.add_paragraph()
    p.paragraph_format.space_before=Pt(52)
    style(p.add_run(n.upper()),vert,15,True)
    style(d.add_paragraph().add_run("Gestion intelligente\nd’une bibliothèque"),bleu,34,True)
    para("Bases de données avancées & NoSQL   •   Pr. Abderrahim El Hafidy")
    titre("Question étudiée")
    para(s)
    titre("Équipe et répartition à compléter")
    table(["Étudiant(e)","Travail réalisé et vérifié"],[["[Nom et prénom]","[Contribution]"],["[Nom et prénom]","[Contribution]"],["[Facultatif]","[Contribution]"]],[6,11])
    titre("Cadre de l’étude")
    para("Catalogue réel Goodbooks-10k. Lecteurs, prêts, avis et paiements fictifs. Le jeu de référence est arrêté au 23 décembre 2026. Les essais utilisent deux serveurs natifs sur la même machine Linux. L’exécution sous Windows et PowerShell reste non vérifiée.")
def finir(n):
    nom=D/("rapport_"+n+".docx")
    d.save(nom)
    subprocess.run(["soffice","-env:UserInstallation="+Path(".profil").resolve().as_uri(),"--headless","--convert-to","pdf","--outdir",str(D),str(nom)],check=True)
def regles():
    page("Contrôles et cas de test")
    para("app/postgres.py coordonne les requêtes SQL dans une transaction ; app/service.py conserve le point d’entrée et la transaction documentaire. Le tableau indique les protections du stockage. Voir tests/regles.py et le journal historique benchmarks/archives/decembre23/execution.txt.")
    table(["Règle","PostgreSQL","MongoDB","Essai"],[
    ["Un prêt actif par copie","Index actif_unique sur les prêts ouverts","Index unique partiel sur copyId","Deux insertions sur la même copie"],
    ["Lecteur et copie existants","Clés étrangères et contrôles transactionnels","Lecture dans la transaction","Identifiant inconnu"],
    ["Clôture au retour","returned et état calculé","returned et status ensemble","Second retour refusé"],
    ["Livre obligatoire","Clé étrangère book_id","File dans le livre","Livre absent"],
    ["Trois prêts au plus","Lecteur verrouillé puis comptage","Écriture de version et comptage","Quatrième refusé"],
    ["Durée de 14 jours","CHECK sur les dates","$expr sur due et start","Échéance identique au départ refusée"],
    ["Suspension ou dette","Fonction et jointure","Contrôle du lecteur et de paid","Blocage puis paiement"],
    ["2 MAD par jour","Fonction de retour","Calcul dans la transaction","3 jours donnent 6 MAD"],
    ["Aucune copie libre","Test sous verrou","Lecture des copies","Livre libre refusé"],
    ["File unique et FIFO","UNIQUE et ordre par id","Contrôle puis ajout en fin de liste","Doublon et priorité des lecteurs 3 puis 4"],
    ["Copie réservée","Affectation de copy_id","Affectation de copyId","Retrait par un tiers refusé"],
    ["Note de 1 à 5, avis unique","CHECK et clé double","Schéma et index unique","0, 6 et doublon refusés"]],[3.6,4.4,4.6,4.4],9)
    titre("Portée des garanties")
    para("Les règles entre plusieurs lignes ou documents supposent le passage par le service. Une écriture directe peut contourner le plafond, le calcul du montant ou la file. Le générateur est contrôlé séparément par tests/integrite.py.")
ouvrir("Rapport de conception","Comment décrire un titre une seule fois tout en suivant séparément chaque exemplaire physique et chaque droit de retrait ?")
page("Besoins et modèle relationnel")
para("Le bibliothécaire crée les fiches, recherche un titre, prête une copie et enregistre le retour. Le lecteur peut réserver un ouvrage indisponible et donner une note. Les rôles décrivent les usages de la même interface locale, sans compte de connexion.")
titre("Parcours d’un lecteur")
para("La recherche combine titre, ISBN, auteur et catégorie. Si une copie est libre, le service contrôle le lecteur et fixe une échéance. Sinon, il ajoute la demande à la file du livre. Au retour, le premier demandeur sans affectation obtient la copie. Il doit encore satisfaire les conditions de prêt.")
d.add_picture("docs/modele.png",width=Cm(16.6))
para("Les flèches vont du parent vers les lignes dépendantes. Sans mention, un parent peut avoir plusieurs enfants ou aucun. La copie affectée est facultative et unique. Un prêt produit au plus une pénalité.")
titre("Choix de normalisation")
para("La colonne isbn stocke un ISBN ou une référence LOC en son absence. Le code de copie identifie un objet physique. La table book_authors évite de répéter les livres écrits à plusieurs. Une catégorie principale par livre suffit ici. Les tags forment une liste descriptive sans attribut associé. Le membre d’une pénalité se retrouve par le prêt.")
page("Folio • deux espaces")
titre("Lecteur")
para("Le lecteur choisit une famille, puis un genre, consulte la disponibilité et ouvre la fiche du livre. La recherche accepte aussi un titre, un auteur ou un code. Quand toutes les copies sont sorties, le lecteur peut ajouter le titre au panier de sa session. Chaque confirmation vérifie de nouveau le stock dans le moteur sélectionné.")
titre("Du panier au retrait")
para("Le panier est temporaire et propre à la session. Chaque ligne validée donne une réservation persistante. Si une ligne échoue, elle reste dans le panier. La file donne la priorité à la plus ancienne demande non affectée. La notification affiche le titre, la copie, le lieu et les horaires. Elle disparaît quand le prêt commence.")
titre("Paiement simulé")
para("Les réservations sont gratuites. Le paiement solde les pénalités en attente du lecteur. Le choix du moyen de simulation ne collecte aucune donnée bancaire. Le reçu affiché est temporaire. Les montants et leur état de règlement sont conservés.")
titre("Administration")
para("Le tableau de bord lit les compteurs et les agrégations de la base choisie. Le personnel peut ajouter un livre ou une copie, gérer les adhérents, prêter et recevoir les exemplaires. Les paramètres de retrait sont enregistrés dans data/retrait.txt. La connexion locale détermine le rôle à partir du compte fictif. Les codes de démonstration ne conviennent pas à une mise en production.")
titre("Données publiques")
para("Le jeu Goodbooks-10k de Zygmunt Zając est adapté sous licence CC BY-SA 4.0. Les tags suggèrent une famille et un genre. On obtient 9 292 ISBN distincts et 708 références locales. Les titres restent dans la langue de la source. Voir data/SOURCE.md.")
page("Dictionnaire relationnel")
para("PK désigne une clé primaire, FK une clé étrangère et U une valeur unique. Les champs sont obligatoires sauf mention contraire. Les identifiants int sont des entiers et bigint accepte une plage plus large.")
table(["Table","Attributs, types et contraintes"],[
["authors","id int PK, name text U. Nom public du contributeur."],
["categories","id int PK, name text U. Genre principal."],
["books","id int PK, isbn text U, title text, category_id int FK categories, tags text[]. L’ISBN reste textuel pour garder les zéros."],
["book_authors","book_id int FK books, author_id int FK authors. PK sur le couple."],
["copies","id int PK, book_id int FK books, status text parmi libre, sorti et reserve."],
["members","id int PK, name text, suspended bool initialement faux."],
["loans","id bigint PK identité, copy_id et member_id int FK copies et members. start_date et due_date de type date. returned date facultative. status text calculé à partir du retour."],
["reservations","id bigint PK identité pour l’ordre, book_id et member_id int FK avec couple unique, copy_id int FK facultative U. Suppression au retrait."],
["penalties","loan_id bigint PK et FK loans, amount int positif pair en MAD, paid bool. Seules les pénalités réellement constatées ont une ligne."],
["reviews","member_id et book_id int FK, PK du couple. rating int de 1 à 5."]],[4,13])
titre("Cycle de vie")
para("Une copie libre passe à sorti lors du prêt. Le retour la rend libre ou la réserve. Un emprunt réservé retire la demande. La date de retour est inclusive pour le calcul du délai. Un retour le jour de l’échéance ne coûte rien.")
page("Modèle documentaire")
para("La fiche books contient les auteurs, catégories, tags, copies et la file. Un catalogue peut donc afficher la disponibilité en lisant un document. Les réservations sont ordonnées dans queue. Le document members garde le nom et la suspension. Un compteur version permet de détecter des emprunts concurrents du même membre.")
titre("Références et historique")
para("Les prêts et les avis grandissent au fil du temps. Des collections séparées évitent de grossir chaque livre. loans conserve bookId pour agréger sans rechercher chaque copie, et amount et paid pour éviter une collection de pénalités. Les dates sont à minuit UTC. reviews référence un membre et un ouvrage.")
titre("Auteur embarqué ou référencé")
table(["Choix","Lecture","Modification"],[["Nom dans books","Le nom arrive avec le titre.","Une correction concerne chaque livre du même auteur."],["Identifiant vers authors","Une jointure $lookup peut retrouver le nom.","Une seule fiche à corriger et des homonymes possibles."]],[4,6,7])
titre("Exemples BSON des collections")
ex=json.loads(Path("mongodb/exemples.json").read_text(encoding="utf8"))
for n,v in ex.items():
    if n=="reviews": v.pop("_id",None)
    para(n+"   "+json.dumps(v,ensure_ascii=False))
para("Les exemples complets, y compris la clé technique de l’avis, figurent dans mongodb/exemples.json. Le validateur est défini dans mongodb/schema.json.")
regles()
finir("conception")
ouvrir("Rapport final","Quelles garanties faut-il pour éviter un double prêt, et quelles opérations bénéficient réellement des index sur ce jeu de données ?")
page("Réalisation et données")
para("Une même interface Streamlit pilote deux implémentations. PostgreSQL conserve les relations et exécute les mouvements par requêtes SQL paramétrées dans une transaction. MongoDB regroupe les données consultées ensemble et utilise des transactions sur un replica set local. Changer la configuration interne ne synchronise aucune écriture.")
titre("Jeu initial contrôlé")
para("Les 10 000 titres viennent de Goodbooks-10k de Zygmunt Zając (CC BY-SA 4.0, voir data/SOURCE.md). Le générateur data/seed.py utilise la graine 116. Pour chaque vague historique, il tire des copies sans remise et associe un seul prêt par lecteur. Les vagues espacées de 21 jours laissent le temps de rendre chaque copie. La dernière vague conserve des prêts ouverts. Les notes sont tirées pour des couples distincts.")
table(["Objet","Volume commun","Contrôle"],[["Livres","10 000","ISBN, titre, catégorie, tags et auteur"],["Copies","30 000","Livre et état de chaque exemplaire"],["Lecteurs","5 000","Identifiant, nom et suspension"],["Prêts","200 000","195 000 clos et 5 000 actifs"],["Avis","20 000","Couple unique et note"]],[4,4,9])
titre("Difficultés résolues")
para("Les serveurs ont été lancés directement en TCP local. Le mode replica set a permis de tester de vraies transactions. Pour comparer les dates, le client convertit les dates BSON en jours civils. Un tri secondaire par identifiant départage les ex æquo.")
titre("Validation")
para("Après réinitialisation des espaces de test, le cycle a rechargé le jeu, contrôlé les valeurs, exercé les règles puis reconstruit le jeu pour les mesures. Les six résultats ont été vérifiés avant et après indexation, puis après nettoyage. Les contrôles couvrent les deux moteurs, le panier Streamlit et le scénario de retrait.")
regles()
page("Transactions et concurrence")
para("Les états ci-dessous illustrent l’essai sur le catalogue de référence. Les démonstrations SQL indépendantes utilisent un petit jeu dans m116_test_pg : voir postgresql/04_emprunt.sql, 09_acid.sql et 10_concurrence.sql.")
table(["Cas","Avant","Étape observée","Après"],[["COMMIT, copie 4","libre, 0 actif","Lecteur 10 accepté","sorti, 1 actif"],["ROLLBACK, copie 5","libre, 0 actif","sorti, puis deuxième essai refusé","libre, 0 actif"],["Concurrence, copie 6","libre, 0 actif","B attend A puis reçoit un refus","sorti, lecteur 13 seul"]],[4,3,6,4])
titre("Validation et annulation")
para("BEGIN ; verrouiller les lignes ; insérer le prêt ; mettre la copie à jour ; COMMIT.")
para("Le prêt et l’état changent ensemble. La cohérence est observée après validation. COMMIT demande la persistance du changement avec fsync et synchronous_commit actifs. Aucun crash matériel n’a été simulé.")
para("BEGIN ; tenter deux prêts actifs de la même copie ; constater le refus ; ROLLBACK.")
para("La deuxième tentative échoue. Le rollback annule aussi la première. Le numéro de séquence peut rester consommé.")
titre("Isolation READ COMMITTED")
para("A verrouille le livre puis prépare le prêt. B attend le verrou du livre. Après COMMIT de A, B constate que la copie est sortie et annule sa transaction.")
para("pg_blocking_pids confirme le blocage. Le verrou FOR UPDATE du livre protège sa file. La transaction verrouille ensuite le lecteur puis la copie. B relit l’état validé par A. Une autre copie du même livre peut aussi attendre, ce qui réduit le parallélisme.")
titre("Retour et transaction documentaire")
para("Le retour ferme le prêt, calcule le retard et attribue la copie au premier demandeur. MongoDB écrit le lecteur et le livre dans la même transaction que le prêt. Une écriture concurrente peut provoquer une nouvelle tentative par with_transaction. Un seul nœud ne protège pas contre la perte du serveur.")
page("Requêtes et sorties communes")
para("tests/parite.py compare les lignes triées, sans arrondir les valeurs. Les scripts postgresql/07_requetes.sql, mongodb/07_requetes.js et 08_agregations.js exposent les deux formulations. Les fichiers JSON historiques du dossier benchmarks conservent chaque réponse complète.")
info=[("catalogue","Suzanne Collins et Ados","livre, titre"),("retards","Échéance dépassée au 23/12/2026","prêt, membre, copie, jours"),("mois","Regroupement par année et mois","mois, nombre"),("historique","Lecteur 42, plus récent en premier","prêt, copie, début, échéance, retour"),("categories","Nombre de prêts par genre","catégorie, nombre")]
table(["Filtre ou calcul","Champs dans l’ordre","Lignes","Première ligne"],[[s,ch,len(lire(n)),", ".join(str(x) if x!=None else "ouvert" for x in lire(n)[0])] for n,s,ch in info],[4.6,4.6,1.6,6.2],9)
titre("Les ouvrages les plus empruntés")
table(["Livre","Titre","Prêts"],lire("top"),[4,8,5],9)
titre("Lecture du résultat")
para("Le classement compte les prêts clos et actifs. PostgreSQL relie les copies aux livres. MongoDB groupe par bookId avant de trier et de limiter le résultat. La jointure retrouve ensuite les titres. Le regroupement mensuel conserve l’année pour distinguer deux mois de janvier. Le calcul des retards ignore les prêts déjà rendus.")
para("Le script 02_crud.js insère un document puis un lot dans chaque collection concernée, filtre les identifiants négatifs, projette les champs utiles, modifie et supprime. L’annulation finale empêche les exemples de modifier les mesures.")
page("Plans d’exécution")
def scans(v):
    return [("Parallel " if v.get("Parallel Aware") else "")+v["Node Type"]] + sum([scans(p) for p in v.get("Plans",[])],[])
pgl=[]
mgl=[]
for n in ["titre","retards"]:
    for phase in ["avant","apres"]:
        v=lire(phase+n)
        r=v["reel"]
        plan=r["Plan"]
        e=v["mongo"]["executionStats"]
        pgl.append([n,phase," / ".join(x for x in scans(plan) if "Scan" in x),v["estime"]["Plan"]["Plan Rows"],plan["Actual Rows"],r["Execution Time"]])
        mgl.append([n,phase,"IXSCAN" if "IXSCAN" in str(v["mongo"]["queryPlanner"]["winningPlan"]) else "COLLSCAN",e["totalDocsExamined"],e["totalKeysExamined"],e["executionTimeMillis"]])
titre("PostgreSQL • EXPLAIN et EXPLAIN ANALYZE")
table(["Cas","Phase","Accès","Estimées","Réelles","ms"],pgl,[2.3,2,6,2.4,2.3,2],9)
para("Les lignes sont celles de la racine du plan. Le filtre ILIKE sur Harry Potter% exploite les trigrammes du titre. Sur les retards, le bitmap repère les lignes et le plan garde un tri. Les estimations diffèrent des lignes réelles car la date et l’état sont liés dans le jeu synthétique.")
titre("MongoDB • executionStats")
table(["Cas","Phase","Accès","Documents","Clés","ms"],mgl,[2.5,2,3.5,3.5,3,2.5],9)
para("Le préfixe sensible à la casse donne ici les mêmes titres que ILIKE pour ce sous-ensemble vérifié. La recherche libre de l’interface ne garantit pas ce plan. Une durée affichée à zéro reflète la résolution en millisecondes. L’index peut lire une clé de frontière supplémentaire.")
titre("Pourquoi cet ordre de colonnes ?")
para("Pour les retards, l’égalité sur status précède l’intervalle sur due_date et id départage les dates. Pour l’historique, member_id limite le lecteur, puis la date et l’identifiant décroissants suivent le tri. Les mêmes principes guident les index MongoDB. ISBN est déjà unique. categories sert au catalogue et copies(book_id) au contrôle de disponibilité.")
para("Les fichiers avanttitre, aprestitre, avantretards et apresretards au format JSON contiennent les arbres complets. Les plans isolés mesurent le serveur. Les répétitions suivantes incluent le client.")
page("Protocole et résultats")
h=lire("machine")
para(f"{h['cpu'].split(':')[-1].strip()}, {h['coeurs']} processeurs logiques visibles, {h['memoire'].split(':')[-1].strip()} visibles. {h['systeme']}. Python {h['python']}, psycopg {h['psycopg']}, PyMongo {h['pymongo']}. PostgreSQL 17.12, shared_buffers 128 Mio, work_mem 4 Mio. MongoDB {h['MongoDB']}, WiredTiger, cache {h['cache']} octets, rs0. Détails dans machine.json.")
para("Chaque série comporte un échauffement écarté puis dix mesures par perf_counter_ns. Connexions ouvertes, opérations séquentielles, résultats lus en entier. Le lot contient 1 000 prêts clos insérés par COPY ou insert_many. Son nettoyage est hors chronomètre. Les clés primaires, _id, unicités, index partiels et validations restent actifs.")
table(["Phase","Opération","Moteur","Méd.","Min","Max","Étendue","Écart type"],mesures,[1.6,2.6,2.5,2,2,2,2.1,2.2],8)
para("Temps en millisecondes. L’étendue vaut maximum moins minimum. L’écart type est celui de l’échantillon. Les valeurs individuelles sont conservées dans brut.csv.")
page("Interprétation et limites")
d.add_picture(str(B/"medianes.png"),width=Cm(16.7))
para("Médianes côté client. Chaque graphique possède sa propre échelle. Une barre courte correspond à un temps plus faible.")
titre("Lire les écarts")
para("La recherche sélective et l’historique profitent des index. L’historique évite de parcourir tous les prêts pour retrouver un lecteur. Le calcul mensuel traite toujours tous les départs et convertit les dates. Ses variations ne suffisent pas à attribuer un effet causal aux index.")
def tailles(p):
    z=lire(p+"index")
    return [round(sum(a[1] for a in z["pg"])/1048576,2),round(sum(sum(a.values()) for a in z["mongo"].values())/1048576,2)]
a,b=tailles("avant"),tailles("apres")
para(f"Les tailles d’index relevées passent de {a[0]} à {b[0]} Mio sous PostgreSQL et de {a[1]} à {b[1]} Mio sous MongoDB. Les moteurs comptabilisent et compressent les pages différemment. Chaque insertion entretient aussi les structures ajoutées aux prêts. La médiane d’insertion monte sous MongoDB. Sous PostgreSQL elle reste proche de la valeur initiale, avec une dispersion accrue.")
titre("Limites de l’expérience")
para("L’ordre fixe des séries, les caches chauds, la charge de la machine partagée (un contrôle du navigateur a chevauché une partie des mesures) et les nettoyages peuvent modifier les temps. Les pilotes, les accusés de réception et les formats de transfert diffèrent. Le genre dominant est déduit des tags et peut être discutable. Le jeu initial n’a ni dette ni file, ces cas sont créés par les tests. Il faudrait répéter à charge concurrente et varier les distributions.")
page("Synthèse et conclusion")
for s,p in [
("Quelles données sont relationnelles ?","Les exemplaires, adhérents, prêts et réservations ont des liens précis. Une clé étrangère empêche un prêt sans lecteur. L’index unique partiel interdit deux prêts ouverts sur une copie tout en autorisant son historique."),
("Quelles données conviennent aux documents ?","Le titre, ses tags, ses auteurs et ses quelques copies sont lus ensemble. Une fiche autonome facilite cette lecture. Une file très longue ou un catalogue d’auteurs partagés justifierait des références."),
("Quelle opération exige le plus ACID ?","Le dernier exemplaire demandé en même temps par deux lecteurs illustre le risque principal. La vérification et la création du prêt doivent être indivisibles. Un retour avec pénalité et réservation demande la même rigueur."),
("Quels index ont aidé et à quel prix ?","Les plans confirment l’utilisation des index de titre et de retard. L’historique devient également plus rapide après ajout des index. Leur coût inclut l’espace, la mise à jour à chaque écriture concernée et la maintenance des pages. Le test groupé ne permet pas d’isoler chaque coût."),
("Quel moteur choisir ?","Pour un service de prêt à règles strictes, je choisirais PostgreSQL pour ses contraintes et ses verrous explicites. Pour un catalogue aux fiches variées, MongoDB facilite les lectures regroupées si la duplication reste maîtrisée.")]:
    titre(s)
    para(p)
titre("Conclusion")
para("Les deux moteurs reproduisent les mêmes réponses métier sur le jeu commun. Le choix dépend des garanties attendues et du profil de lecture. Pour une exploitation réelle, il faudrait gérer les accès, les sauvegardes, l’expiration des réservations et le contrôle des saisies antidatées. Les mesures locales ne prédisent pas les performances d’un autre déploiement.")
finir("final")
ouvrir("Rapport technique et fonctionnel","Comment Folio permet-il à un lecteur de réserver un ouvrage puis de le retirer, sans avoir à connaître le système de stockage utilisé ?")
page("Parcours du lecteur")
para("Folio est une bibliothèque de prêt physique. Les rayons reprennent la présentation d’une librairie en ligne. Les exemplaires sont retirés au comptoir et les réservations sont gratuites.")
d.add_picture("docs/archives/captures/Folio_Accueil.png",width=Cm(16.6))
titre("Navigation publique")
table(["Page","Fonction attendue"],[
["Accueil","Découvrir des sélections par famille et lancer une recherche rapide."],
["Catalogue","Croiser titre, auteur, ISBN, famille, genre et disponibilité. Ouvrir une fiche, identifier les copies et consulter les notes."],
["Réserver","Réunir les livres indisponibles dans un panier. Retirer une ligne ou confirmer après connexion."],
["Connexion","Ouvrir une session de lecteur ou de bibliothécaire avec un compte fictif. Aucun choix technique dans le formulaire."]],[3.4,13.6])
page("Du panier au comptoir")
titre("Un exemple concret")
para("Le lecteur 42 ouvre la fiche de Harry Potter: Film Wizardry, livre 2001. Les trois exemplaires sont sortis. Il place le titre dans son panier. La session conserve ce choix pendant la connexion. La demande est enregistrée uniquement au moment de la confirmation.")
table(["Événement","État enregistré","Ce que voit le lecteur"],[
["Ajout au panier","Identifiant dans la session web","Une ligne modifiable, sans droit de priorité."],
["Confirmation","Réservation du titre sans copie affectée","Mention en attente dans Mes livres."],
["Retour de la copie 6001","Prêt clôturé, copie réservée au premier lecteur en attente","Avis de retrait avec lieu et horaires."],
["Remise du livre","Demande supprimée et prêt ouvert si le compte est autorisé","La date limite et la copie apparaissent dans les emprunts."]],[4,6.4,6.6])
titre("Cas particuliers")
para("Une copie redevenue libre avant la validation entraîne un refus. Deux demandes actives pour le même titre et le même lecteur sont interdites. Chaque ligne du panier est traitée dans sa propre transaction. Après un succès partiel, seules les demandes non validées restent à traiter.")
para("Le prêteur vérifie le compte au retrait. Une suspension, un impayé ou trois prêts actifs bloquent le nouvel emprunt. Le délai est de 14 jours. Une pénalité de 2 MAD par jour est calculée au retour. Le règlement simulé solde les pénalités du compte sans demander de coordonnées bancaires.")
titre("Notification")
para("Une copie attribuée déclenche un message dans Mes livres. Lorsque la page reste ouverte, un contrôle périodique de la file peut actualiser l’écran après environ 20 secondes. Aucun courriel ou SMS n’est expédié.")
page("Fonctions du bibliothécaire")
d.add_picture("docs/archives/captures/Folio_Administration.png",width=Cm(16.6))
titre("Suivre l’activité")
para("Le tableau de bord compte les titres, les exemplaires disponibles, les prêts ouverts et les retards à la date de travail. La courbe d’activité est représentée par des barres mensuelles. Le classement additionne les prêts ouverts et rendus pour chaque titre.")
titre("Gérer le comptoir et le fonds")
para("Le bibliothécaire enregistre les prêts, les retours et les demandes. Gestion permet d’ajouter des titres et des exemplaires, d’inscrire un adhérent et de suspendre ou réactiver son compte. Les paramètres définissent le lieu et les horaires affichés dans les notifications.")
titre("Limites de la démonstration")
para("La connexion distingue des profils fictifs avec des codes de démonstration partagés. Il n’y a ni inscription en ligne, ni récupération de mot de passe, ni paiement réel. Ce prototype doit rester local.")
page("Langages et outils employés")
table(["Élément","Responsabilité","Fichier à présenter"],[
["Python 3.12","Traite les actions, vérifie les règles, construit les données et exécute les tests.","app/service.py, local.py, tests/"],
["SQL","Crée les tables, impose les contraintes, interroge les données et étudie les plans.","postgresql/01_creation.sql et postgresql/11_plans.sql"],
["Transactions SQL","Verrouille les lignes et valide ensemble les écritures d’un mouvement.","postgresql/04_emprunt.sql et app/postgres.py"],
["JavaScript","Envoie les commandes de validation, CRUD, transactions, indexation et agrégation via mongosh.","Guide et scripts dans mongodb/"],
["HTML et CSS","Structurent le bandeau, les couvertures et la navigation et règlent la présentation.","app/hero.html, app/style.css"],
["PowerShell","Prépare l’environnement virtuel et appelle le lanceur sous Windows.","projet.ps1"],
["JSON et BSON","JSON décrit les validateurs et les exemples. BSON représente les documents dans MongoDB.","mongodb/schema.json et exemples.json"],
["CSV et DOT","CSV transporte les titres et mesures. DOT décrit les graphes de données.","data/catalogue.csv et docs/Architecture_*.dot"]],[3.4,8.1,5.5],9)
titre("Bibliothèques et dépendances")
para("Streamlit construit les pages en Python et gère la session. Psycopg communique avec PostgreSQL. PyMongo exécute les opérations documentaires et les transactions. Les versions directes sont fixées dans requirements.txt.")
para("Matplotlib génère les graphiques du rapport. python-docx écrit les documents Word. LibreOffice assure l’export PDF et Graphviz dessine les modèles. Ces programmes de documentation sont distincts des dépendances du site.")
page("Architecture d’exécution")
para("Le navigateur ouvre 127.0.0.1 sur le port 8502. Streamlit appelle le code Python dans un seul projet. Les deux serveurs sont installés localement. Un seul moteur traite les opérations d’une session. Le choix est lu au démarrage à partir de .env.")
table(["Couche","Responsabilité"],[
["Présentation","app/interface.py définit les pages, le panier, le formulaire de connexion et l’affichage des notifications."],
["Consultation","app/lectures.py adapte les résultats des deux moteurs au même format. Les métadonnées du catalogue sont mises en cache. Le stock est relu séparément."],
["Écritures","app/service.py délègue les mouvements aux requêtes SQL transactionnelles ou à une transaction documentaire. Le contrôle final de la disponibilité a lieu pendant l’écriture."],
["Accès","app/db.py ouvre les connexions locales. PostgreSQL utilise le port 55432 et MongoDB le port 27027 pour cette installation."],
["Initialisation","init-pg et init-mongo chargent des bases vierges. Le démarrage normal ne charge aucune donnée. Les deux cycles utilisent des bases de test séparées."],
["Expérimentation","Les cycles rejouent les contrôles indépendamment. Les chronométrages comparatifs archivés excluent le rendu web."]],[4.2,12.8])
titre("Deux implémentations indépendantes")
para("Le moteur par défaut est PostgreSQL. Une modification interne permet d’étudier MongoDB après redémarrage. Les deux bases sont chargées depuis les mêmes données. Une réservation confirmée dans une base ne se propage pas à l’autre. Ce choix évite de prétendre garantir une transaction distribuée.")
titre("Données et origine")
para("Goodbooks-10k fournit les métadonnées de 10 000 livres. Les tags déterminent le genre dominant. Les 708 références locales pallient les codes manquants, invalides ou répétés. Les exemplaires, membres et transactions sont fictifs. Voir data/SOURCE.md.")
page("Architecture PostgreSQL")
d.add_picture("docs/archives/diagrammes/Architecture_PostgreSQL.png",width=Cm(13.2))
para("Les flèches vont du parent à ses dépendances. Une copie appartient à un livre. Chaque prêt relie une copie à un adhérent. Une réservation vise le livre, puis reçoit éventuellement une copie. Une pénalité est liée à un seul prêt.")
para("La transaction verrouille le livre, le lecteur et la copie. L’index partiel actif_unique protège les prêts ouverts. Les index de recherche accélèrent notamment la consultation de l’historique par adhérent et par date.")
page("Architecture MongoDB")
d.add_picture("docs/archives/diagrammes/Architecture_MongoDB.png",width=Cm(16.6))
titre("Lire le diagramme")
para("Ici, la flèche part de la référence et rejoint sa cible. Le livre porte ses auteurs, ses catégories, ses exemplaires et la file de demandes. Le champ queue contient memberId puis copyId lorsque le retrait est possible. Le prêt garde le montant et l’état de paiement.")
titre("Garantir un mouvement cohérent")
para("La transaction modifie le livre, le lecteur et le prêt. Une écriture du champ version du lecteur force la détection des opérations simultanées sur cette fiche. Les validateurs contrôlent les types et les dates. Le service vérifie les références, car MongoDB ne fournit pas de clés étrangères entre ces collections.")
para("Le replica set rs0 à un membre permet les transactions multidocuments sur le poste de démonstration. Il ne fournit aucune redondance en cas de perte de la machine.")
page("Validation et limites")
titre("Vérifications reproductibles")
table(["Preuve","Contrôle réalisé"],[
["tests/integrite.py","Rapproche les informations des deux modèles, les mouvements et les états du stock."],
["tests/regles.py","Provoque les refus métier, le conflit de deux sessions, la validation et l’annulation SQL."],
["tests/folio.py","Valide les indicateurs, la priorité de retrait et le paiement sur les deux bases."],
["tests/parcours.py","Contrôle la navigation publique, les sessions de démonstration, la réservation, le retour, la notification et le paiement."],
["tests/parite.py","Compare les six résultats triés avec les mêmes paramètres."],
["benchmarks/","Conserve les temps bruts, les résumés, les plans et le journal. Le rapport final explique les écarts."]],[4.7,12.3])
titre("Ce qui reste à vérifier sur le poste du groupe")
para("Les essais utilisent Linux. Sous Windows, vérifier que PowerShell trouve Python et les exécutables des deux serveurs. Vérifier le démarrage avec Ctrl+Maj+B dans VS Code et refaire les captures sur le poste de présentation.")
titre("Conclusion")
para("Folio sépare la navigation du public et le travail du bibliothécaire. Le lecteur retrouve ses demandes dans une interface unique. L’équipe peut ensuite étudier le même scénario dans les deux modèles, expliquer les garanties d’intégrité et confronter les temps aux plans réels.")
finir("technique_fonctionnel")
