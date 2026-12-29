"""Folio • interface française de prêt et de réservation."""
import re,base64,os
from datetime import date,timedelta
from pathlib import Path
from html import escape as h
import streamlit as st
from app.lectures import (catalogue, stock, fiche, compte, chiffres, chercher,
                          favoris, avis_textes, details_prets, activites)
from app.service import agir, position_attente
from app.acces import verifier
st.set_page_config(page_title="Folio · Bibliothèque",layout="wide",initial_sidebar_state="collapsed")
def ressource(n):
    return Path(__file__).with_name(n).read_text(encoding="utf8")
st.html("<style>"+ressource("style.css")+"</style>")
S=st.session_state
cache=st.cache_resource(show_spinner="Ouverture des rayons…")(catalogue)
def aller(p):
    S.vue=p
def succes(msg):
    S.info=msg
    st.rerun()
def mouvement(action, lecteur, cible=0, **champs):
    return agir(base, S.get("profil"), action, lecteur, cible, j, **champs)
def bouton(label,key,primaire=False,**kw):
    return st.button(label,key=key,type="primary" if primaire else "secondary",use_container_width=True,**kw)
def entier(label,key,v=1):
    return st.number_input(label,1,2147483647,v,key=key)
def couverture(b):
    t=h(b["titre"])
    lien=b["image"]
    couleur=["#d6e6df","#f0e0cf","#e2deed","#e2e8d4","#f0d9d2"][b["id"]%5]
    local=Path(__file__).with_name("couvertures")/f"{b['id']}.jpg"
    img=re.fullmatch(r"https://images\.gr-assets\.com/[a-zA-Z0-9./_-]+",lien)
    if lien and local.exists():
        lien="data:image/jpeg;base64,"+base64.b64encode(local.read_bytes()).decode()
    img=f'<span class="vignette" style="background-image:url({lien})"></span>' if img else ""
    st.html(f'<div class="shelf" style="background:{couleur}"><div class="cover">{t[:62]}{img}</div></div>')
def ouvrir(i):
    S.livre=i
    S.origine=S.vue
    aller("Fiche")
@st.dialog("Confirmer l’emprunt")
def confirmation(i):
    livre=livres[i]
    couverture(livre)
    st.subheader(livre["titre"])
    st.write(livre["auteur"])
    st.write("Le prêt de 14 jours commence lorsque le comptoir confirme la remise.")
    if st.button("Confirmer mon emprunt",type="primary"):
        try:
            membre=S.profil
            copies,_=fiche(base,i)
            copie=next((x for x,s in copies if s=="libre"),None)
            if copie is None: raise ValueError("Aucun exemplaire disponible.")
            mouvement("demander",membre,copie)
        except Exception as erreur:
            st.error(message(erreur))
            return
        aller("Mes livres")
        succes(f"Exemplaire à retirer au comptoir : {lieu} · {horaires}.")

def cartes(ids):
    for k in range(0,len(ids),5):
        for col,i in zip(st.columns(5),ids[k:k+5]):
            with col:
                b=livres[i]
                couverture(b)
                libre=dispo.get(i,0)
                etat=f"{libre} en rayon" if libre else "Sur réservation"
                st.html(f'<div class="tag {"" if libre else "wait"}">{etat} · {h(b["genre"])}</div><div class="name">{h(b["titre"])}</div><div class="author">{h(b["auteur"])}</div>')
                bouton("Voir le livre" if libre else "Réserver",f"voir{i}",not libre,on_click=ouvrir,args=(i,))
                if m and libre and bouton("Emprunter",f"pret{i}",True):
                    confirmation(i)
def accueil():
    texte,dessin=ressource("hero.html").split("<svg",1)
    svg="<svg"+dessin.split("</svg>")[0]+"</svg>"
    url="data:image/svg+xml;base64,"+base64.b64encode(svg.encode()).decode()
    st.html(texte+f'<img class="illustration" alt="" src="{url}"></div>')
    gauche,droite=st.columns([5,1],vertical_alignment="bottom")
    with gauche: requete=st.text_input("Recherche rapide",placeholder="Un titre, un auteur, un ISBN…",label_visibility="collapsed",key="rapide")
    with droite:
        if bouton("Rechercher","lancer",True) or requete:
            S.requete=requete
            S.pop("filtre",None)
            aller("Catalogue")
            st.rerun()
    subset=list(livres)
    for titre,critere in [("Les incontournables",lambda i:dispo.get(i)),("Les plus attendus · à réserver",lambda i:not dispo.get(i)),("Romans & classiques",lambda i:livres[i]["famille"]=="Romans" and i>20),("Cap sur l’imaginaire",lambda i:livres[i]["famille"]=="Imaginaire" and i>20)]:
        st.subheader(titre)
        cartes([i for i in subset if critere(i) and livres[i]["image"]][:5])

def rayon():
    st.title("Catalogue")
    if "filtre" not in S: S.filtre=S.pop("requete","")
    recherche=st.text_input("Recherche",key="filtre",placeholder="Rechercher un titre, un auteur, un genre ou un ISBN…",label_visibility="collapsed")
    a,b,c=st.columns(3)
    famille=a.selectbox("Famille",["Tous les rayons"]+sorted({v["famille"] for v in livres.values()}))
    genre=b.selectbox("Genre",["Tous les genres"]+sorted({v["genre"] for v in livres.values()}))
    etat=c.selectbox("Disponibilité",["Toutes","En rayon","Sur réservation"])
    ids=chercher(base, recherche, None if famille=="Tous les rayons" else famille,
                 None if genre=="Tous les genres" else genre,
                 None if etat=="Toutes" else etat=="En rayon")
    ids=[i for i in ids if i in livres]
    st.subheader(f"{len(ids):,} résultats".replace(","," "))
    if not ids: st.info("Essayez un autre mot ou élargissez les filtres.")
    else:
        p=st.selectbox("Page",range(1,(len(ids)+14)//15+1)) if len(ids)>15 else 1
        cartes(ids[(p-1)*15:p*15])
def detail():
    i=S.livre
    b=livres.get(i)
    st.button("← Retour",on_click=aller,args=(S.origine,))
    if b is None:
        st.info("Cet ouvrage n’est plus au catalogue.")
        return
    gauche,droite=st.columns([1,2])
    with gauche: couverture(b)
    with droite:
        st.caption(b["famille"]+"   /   "+b["genre"])
        st.title(b["titre"])
        st.write(b["auteur"]," · ",b["annee"])
        st.caption(("Référence locale " if b["code"].startswith("LOC") else "ISBN ")+b["code"]+f"   ·   Livre {i}")
        copies,notes=fiche(base,i)
        st.write(f"★ {sum(notes)/len(notes):.1f} sur 5 · {len(notes)} avis" if notes else "Aucun avis")
        libres=[str(x) for x,s in copies if s=="libre"]
        if libres: st.success("Disponible au comptoir · Exemplaires "+", ".join(libres))
        elif not copies: st.info("Aucun exemplaire enregistré.")
        elif i in dict(file): st.info("Une réservation est déjà en cours.")
        elif i in panier: bouton("Ouvrir mon panier","ouvrir",True,on_click=aller,args=("Panier",))
        elif bouton("Ajouter au panier de réservations","ajouter",True):
            panier.append(i)
            aller("Panier")
            st.rerun()
        if m and libres and bouton("Emprunter","pret_fiche",True):
            confirmation(i)
        if m:
            deja = i in favoris(base,m)
            if bouton("Retirer des favoris" if deja else "Ajouter aux favoris","favori"):
                mouvement("defavori" if deja else "favori",m,i)
                succes("Favoris mis à jour.")
        with st.expander("Donner mon avis"):
            note=st.slider("Ma note",1,5,4)
            commentaire=st.text_area("Mon avis (facultatif)",max_chars=1000)
            if not m: st.caption("Connectez-vous pour publier un avis.")
            elif st.button("Publier l’avis"):
                mouvement("avis",m,i,note=note,commentaire=commentaire)
                succes("Merci pour votre avis.")
            for etoiles,texte in avis_textes(base,i):
                st.caption(f"{etoiles}/5")
                st.text(texte)
def caisse():
    st.title("Panier" if m else "Réserver")
    st.caption("Réservations gratuites · Le prêt commence au retrait en bibliothèque.")
    if not panier: st.info("Votre panier est vide. Les titres déjà empruntés peuvent être réservés.")
    for i in panier.copy():
        a,b,c=st.columns([1,4,1])
        livre=livres.get(i)
        if livre:
            with a: couverture(livre)
        b.subheader(livre["titre"] if livre else f"Ouvrage retiré · {i}")
        if livre: b.write(livre["auteur"])
        b.caption("File d’attente · 0 MAD")
        if c.button("Retirer",key=f"r{i}"):
            panier.remove(i)
            st.rerun()
    if panier and not m:
        st.info("Connectez-vous pour confirmer. Votre panier sera conservé.")
        bouton("Se connecter","connexion_panier",True,on_click=aller,args=("Connexion",))
        return
    if panier and bouton("Confirmer mes réservations · 0 MAD","confirmer",True):
        for i in panier.copy():
            try:
                mouvement("reserver",m,i)
                panier.remove(i)
                st.success(livres[i]["titre"]+" · réservation confirmée")
            except Exception as e: st.error(livres.get(i,{}).get("titre",f"Ouvrage {i}")+" · "+message(e))
        if not panier:
            aller("Réservations")
            succes("Réservations confirmées. Consultez vos notifications pour le retrait.")
def personnel():
    st.title("Mes emprunts")
    st.caption(f"{identite[0]} · "+("Compte suspendu" if identite[1] else "Compte actif"))
    st.subheader("Notifications de retrait")
    if not file: st.caption("Aucune réservation en cours.")
    for i,x in file:
        if x: st.html(f'<div class="notice"><b>Votre livre est prêt !</b> Venez retirer {h(livres[i]["titre"])} · exemplaire {x} · {h(lieu)} · {h(horaires)}.</div>')
        else: st.write("En attente · "+livres[i]["titre"])
    st.subheader("Mes emprunts")
    details=details_prets(base,m)
    for i,x,fin,r,_,_ in prets:
        if r: continue
        debut,retrait,prolonge=details[x,fin]
        if retrait is None:
            st.info(f"{livres[i]['titre']} · exemplaire {x} à retirer au comptoir.")
            continue
        jours=max(0,(j-fin).days)
        vignette,resume=st.columns([1,4])
        with vignette: couverture(livres[i])
        with resume:
            st.badge("En retard" if jours else "En cours",color="red" if jours else "green")
            st.caption(f"Emprunt du {debut:%d/%m/%Y} · "+("Échéance dépassée" if jours else f"{(fin-j).days} jours restants"))
        st.write(livres[i]["titre"],f" · n° {x} · à rendre le {fin:%d/%m/%Y}")
        if jours: st.warning(f"{jours} jours de retard · estimation {jours*2} MAD au retour")
        elif not prolonge and bouton("Prolonger de 7 jours",f"prolonger{x}"):
            succes(mouvement("prolonger",m,x))
    st.subheader(f"Pénalités à régler · {dette} MAD")
    if dette:
        st.caption("Paiement fictif uniquement. Aucune donnée bancaire n’est demandée.")
        moyen=st.radio("Mode de simulation",["Carte de démonstration","Espèces au comptoir"])
        if bouton(f"Simuler le paiement de {dette} MAD","payer",True):
            mouvement("payer",m)
            succes(f"Reçu de simulation · {moyen} · {dette} MAD · aucun débit réel.")
    with st.expander("Historique des retours"):
        st.dataframe([{"Titre":livres[i]["titre"],"Copie":x,"Emprunt":details[x,f][0],"Échéance":f,"Retour":r,"Pénalité MAD":a,"Soldé":p} for i,x,f,r,a,p in prets if r],hide_index=True)
def reservations():
    st.title("Mes réservations")
    if not file: st.info("Aucune réservation en cours.")
    for i,copie in file:
        st.subheader(livres[i]["titre"])
        if copie:
            st.success(f"Prêt à retirer · {lieu} · {horaires}")
        else:
            st.write(f"Position dans la file : {position_attente(base,m,i)}")
        if bouton("Annuler la réservation",f"annuler{i}"):
            succes(mouvement("annuler",m,i))

def notifications():
    st.title("Notifications")
    for i,copie in file:
        st.info(livres[i]["titre"]+(" · Prêt à retirer : "+lieu if copie else " · Réservation confirmée"))
    details=details_prets(base,m)
    for i,copie,fin,retour,montant,paye in prets:
        titre=livres[i]["titre"]
        if retour:
            if not paye: st.warning(f"{titre} · Pénalité à régler : {montant} MAD")
            continue
        if details[copie,fin][1] is None:
            st.info(f"{titre} · Exemplaire à retirer au comptoir")
            continue
        reste=(fin-j).days
        if reste<0: st.warning(f"{titre} · {-reste} jours de retard · {-2*reste} MAD estimés")
        elif reste<=3: st.warning(f"{titre} · Retour dans {reste} jours")
        else: st.info(f"{titre} · Emprunt confirmé")
    if not file and not prets: st.caption("Aucune notification.")

def profil_client():
    st.title("Mon profil")
    st.subheader(identite[0])
    st.write(f"Adhérent n° {m} · "+("Compte suspendu" if identite[1] else "Compte actif"))
    st.write(f"Pénalités à régler : {dette} MAD")
    st.subheader("Mes favoris")
    ids=favoris(base,m)
    if not ids: st.caption("Aucun favori.")
    for i in ids:
        if i in livres:
            bouton(livres[i]["titre"],f"favori{i}",on_click=ouvrir,args=(i,))

def tableau():
    st.title("Tableau de bord")
    st.caption(f"Situation au {j:%d/%m/%Y}")
    n,mois,top=chiffres(base,j)
    for c,t,v in zip(st.columns(4),["Ouvrages","Copies libres","Emprunts actifs","Retards"],[len(livres),sum(dispo.values()),n[0],n[1]]):
        c.metric(t,f"{v:,}".replace(","," "))
    a,b=st.columns([1.4,1])
    with a:
        st.subheader("Prêts par mois")
        st.bar_chart([{"Mois":k,"Prêts":v} for k,v in reversed(mois)],x="Mois",y="Prêts",color="#207563",height=290)
    with b:
        st.subheader("Titres les plus empruntés")
        for i,v in top: st.write(f"**{v} prêts** · {livres[i]['titre']}")
    for c,t,v in zip(st.columns(3),["Adhérents","Réservations","Impayés en MAD"],n[2:]): c.metric(t,v)
def guichet():
    st.title("Comptoir")
    a,b=st.columns(2)
    lecteur= a.number_input("Adhérent",1,2147483647,1)
    actions={"Emprunt":"emprunter","Retour":"retour","Réservation":"reserver",
             "Confirmer le retrait":"retirer","Annuler une réservation":"annuler",
             "Enregistrer un paiement simulé":"payer"}
    action=b.selectbox("Opération",list(actions))
    ident,attente,historique,du=compte(base,lecteur)
    details=details_prets(base,lecteur)
    st.caption(f"{ident[0]} · dette {du} MAD · "+("suspendu" if ident[1] else "actif"))
    for i,x in attente:
        st.info(livres[i]["titre"]+(" · à remettre, copie "+str(x) if x else " · en attente"))
    for i,x,fin,r,montant,paye in historique:
        if not r:
            retrait=details[x,fin][1]
            st.write(f"N° {x} · {livres[i]['titre']} · "+
                     (f"échéance {fin:%d/%m/%Y}" if retrait else "remise physique à confirmer"))
        elif montant and not paye:
            st.warning(f"Copie {x} · pénalité impayée : {montant} MAD")
    ref=0
    if action!="Enregistrer un paiement simulé":
        ref=entier("Livre" if actions[action] in ("reserver","annuler") else "Exemplaire","ref")
    else:
        st.caption("Simulation uniquement — aucun débit ni donnée bancaire.")
    if bouton("Valider le mouvement","act",True):
        resultat=mouvement(actions[action],lecteur,ref)
        succes(resultat or "Paiement simulé enregistré.")
def gerer():
    st.title("Gestion de la bibliothèque")
    gestion,journal=st.tabs(["Catalogue et adhérents","Journal des activités"])
    with gestion:
        actions={"Créer un ouvrage":"livre","Modifier un ouvrage":"modifier_livre",
                 "Supprimer un ouvrage":"supprimer_livre","Ajouter un exemplaire":"copie",
                 "Supprimer un exemplaire":"supprimer_copie","Inscrire un adhérent":"lecteur",
                 "Modifier un adhérent":"modifier_lecteur","Supprimer un adhérent":"supprimer_lecteur",
                 "Suspendre":"suspendre","Réactiver":"réactiver"}
        a=actions[st.selectbox("Action",list(actions))]
        ouvrage="livre" in a or "copie" in a
        x=entier("N° du livre",f"ouvrage{a}",10001 if a=="livre" else 1) if ouvrage else 0
        u=(entier("N° d’exemplaire",f"numero{a}",30001 if a=="copie" else 1) if "copie" in a
           else (1 if ouvrage else entier("N° d’adhérent",f"numero{a}",5001 if a=="lecteur" else 1)))
        courant=livres.get(x,{}) if a=="modifier_livre" else {}
        if "copie" in a and x in livres:
            st.caption("Exemplaires : "+(", ".join(f"{i} ({etat})" for i,etat in fiche(base,x)[0]) or "aucun"))
        champs={}
        if a in ("livre","modifier_livre"):
            for champ,label,source in [("nom","Titre","titre"),("isbn","ISBN","code"),
                                       ("auteur","Auteur","auteur"),("genre","Genre","genre")]:
                champs[champ]=st.text_input(label,courant.get(source,""),key=f"{a}{x}{champ}")
        if a in ("lecteur","modifier_lecteur"):
            champs["nom"]=st.text_input("Nom",key=f"{a}{u}nom")
        confirme=not a.startswith("supprimer") or st.checkbox("Confirmer la suppression",key=f"conf{a}{u}{x}")
        if bouton("Enregistrer","enreg",True,disabled=not confirme):
            mouvement(a,u,x,**champs)
            cache.clear()
            succes("Modification enregistrée.")
    with journal:
        st.dataframe(activites(base),column_config={0:"Auteur",1:"Action",2:"Description",3:"Date"},hide_index=True)
def parametres():
    st.title("Paramètres")
    st.write("Les informations de retrait sont communes aux lecteurs de cette installation.")
    l=st.text_input("Point de retrait",lieu)
    hor=st.text_input("Horaires de retrait",horaires)
    if st.button("Enregistrer les paramètres"):
        if not l.strip() or not hor.strip(): raise ValueError("Renseignez le lieu et les horaires.")
        config.write_text(l.strip()+"\n"+hor.strip(),encoding="utf8")
        succes("Informations de retrait enregistrées.")
    st.caption("Règles du projet · 3 emprunts simultanés · 14 jours · 2 MAD par jour · file FIFO.")
    if st.button("Rafraîchir les métadonnées du catalogue"):
        cache.clear()
        st.rerun()

@st.fragment(run_every="20s")
def actualiser_retraits(moteur,lecteur,anciens):
    # Un retour au comptoir met également à jour un navigateur resté ouvert.
    if compte(moteur,lecteur)[1]!=anciens:
        st.rerun()

def identifier():
    email=S.courriel.strip().lower()
    code=S.code_acces
    lecteur=re.fullmatch(r"lecteur([1-9][0-9]{0,8})@folio.test",email)
    S.code_acces=""
    if not verifier(email,code):
        S.refus=True
        return
    if email=="admin@folio.test":
        S.profil="admin"
        S.session_auth=True
        S.vue="Tableau"
    elif lecteur:
        numero=int(lecteur[1])
        try: compte(base,numero)
        except Exception:
            S.refus=True
            return
        S.profil=numero
        S.session_auth=True
        S.vue="Panier" if panier else "Mes livres"
    else: S.refus=True

def connexion():
    _,centre,_=st.columns([1,1.45,1])
    with centre:
        st.title("Connexion")
        st.caption("Retrouvez vos réservations, vos prêts et vos avis.")
        with st.form("connexion"):
            st.text_input("Adresse e-mail",placeholder="prenom@exemple.fr",key="courriel")
            st.text_input("Code d’accès",type="password",key="code_acces")
            st.form_submit_button("Se connecter",type="primary",use_container_width=True,on_click=identifier)
        if S.pop("refus",False): st.error("Adresse ou code incorrect.")
        st.caption("Environnement de démonstration · Utilisez les comptes fictifs du guide.")

def quitter():
    S.clear()
    S.vue="Accueil"

def message(e):
    texte=str(e).splitlines()[0]
    if "duplicate key" in texte: return "Cet identifiant, cet ISBN ou cet avis existe déjà."
    if getattr(e,"sqlstate",None)=="23503": return "Modification impossible : historique, référence inconnue ou données liées."
    if isinstance(e,ValueError) or getattr(e,"sqlstate",None)=="P0001": return texte
    return "Opération impossible. Vérifiez les informations saisies ou contactez la bibliothèque."

def application():
    global base,m,j,livres,panier,identite,file,prets,dette,dispo,lieu,horaires,config
    base="MongoDB" if os.getenv("FOLIO_MOTEUR")=="mongo" else "PostgreSQL"
    config=Path("data/retrait.txt")
    lieu,horaires=config.read_text(encoding="utf8").splitlines() if config.exists() else ("Accueil de la bibliothèque","Lun. – ven. · 9 h – 17 h")
    S.setdefault("vue","Accueil")
    if not S.get("session_auth"):
        S.pop("profil",None)
    profil=S.get("profil")
    admin=profil=="admin"
    m=profil if isinstance(profil,int) else None
    panier=S.setdefault("choix",[])
    file=[]
    j=S.get("jour",date.today()) if admin else date.today()
    if admin:
        pages={"Tableau":("Tableau de bord",tableau),"Comptoir":("Prêts et retours",guichet),"Gestion":("Gestion",gerer),"Paramètres":("Paramètres",parametres)}
    else:
        pages={"Accueil":("Accueil",accueil),"Catalogue":("Catalogue",rayon),"Panier":("Réserver"+(f" ({len(panier)})" if panier else ""),caisse)}
        if m:
            pages.update({"Panier":("Panier",caisse),"Mes livres":("Mes emprunts",personnel),
                          "Réservations":("Mes réservations",reservations),"Notifications":("Notifications",notifications),
                          "Profil":("Mon profil",profil_client)})
        else: pages["Connexion"]=("Connexion",connexion)
    if S.vue not in pages and (admin or S.vue!="Fiche"): S.vue=next(iter(pages))
    with st.container(key="navigation"):
        cols=st.columns([2.7]+[1.35 if admin else 1 for _ in pages]+([1.2] if profil else []),vertical_alignment="center")
        cols[0].html('<div class="brand"><span class="mark">f</span>folio</div>')
        for col,(cle,(label,_)) in zip(cols[1:],pages.items()):
            with col: bouton(label,"nav"+cle,S.vue==cle,on_click=aller,args=(cle,))
        if profil:
            with cols[-1]: bouton("Déconnexion","sortie",on_click=quitter)
    if admin:
        with st.expander("Date de travail · "+j.strftime("%d/%m/%Y")):
            j=st.date_input("Date de simulation",j,min_value=date(2026,12,23),format="DD/MM/YYYY")
            S.jour=j
    if S.vue=="Connexion":
        connexion()
        return
    livres=cache(base)
    if m:
        identite,file,prets,dette=compte(base,m)
        actualiser_retraits(base,m,file)
        n=sum(x is not None for _,x in file)
        if n and S.vue!="Réservations": st.success(f"{n} retrait(s) disponible(s) · Consultez Mes réservations.")
    if "info" in S: st.success(S.pop("info"))
    if S.vue in ("Accueil","Catalogue","Tableau"): dispo=stock(base)
    if S.vue=="Fiche": detail()
    else: pages[S.vue][1]()
    st.divider()
    st.caption("Folio · Bibliothèque universitaire · EST Khénifra")
try:
    application()
except Exception as erreur:
    st.error(message(erreur))
