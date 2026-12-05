"""Application Streamlit : aide à la décision pour une chaîne logistique de boissons.

Lancer :  streamlit run app.py
"""
import os

import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from src import data_loader as dl
from src import scenarios as sc
from src import visualisations as viz
from src.module_a_reseau import calculer_reseau
from src.parametres import Parametres
from src.pipeline import (NOMS, exporter_csv_zip, exporter_excel, exporter_json, executer,
                          tables_resultats)

RACINE = os.path.dirname(os.path.abspath(__file__))
DOSSIER_DONNEES = os.path.join(RACINE, "data")

st.set_page_config(page_title="Chaîne logistique · Aide à la décision", page_icon="🚚",
                   layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 2rem; max-width: 1300px;}
div[data-testid="stMetric"] {background:#f3f6fa; border-radius:10px; padding:12px 14px;}
div[data-testid="stMetricLabel"] p {font-size:0.8rem; color:#666;}
.chaine {display:flex; gap:8px; flex-wrap:wrap; align-items:stretch; margin:8px 0 16px 0;}
.module {flex:1; min-width:150px; background:#f3f6fa; border-radius:10px; padding:12px 14px;
         border-top:4px solid #257de0;}
.module b {display:block; margin-bottom:4px;}
.module small {color:#666;}
.fleche {align-self:center; color:#999; font-size:1.4rem;}
</style>""", unsafe_allow_html=True)


# --------------------------------------------------------------------------- état
def init():
    if "donnees" not in st.session_state:
        st.session_state.donnees = dl.charger_dossier(DOSSIER_DONNEES)
        st.session_state.source = "Jeu de données d'exemple (dossier data/)"
    st.session_state.setdefault("resultat", None)
    st.session_state.setdefault("res_scenarios", None)
    st.session_state.setdefault("cache_A", {})


def tnd(v):
    return f"{v:,.0f}".replace(",", " ") + " TND"


def entete(titre, sous_titre=None):
    st.title(titre)
    if sous_titre:
        st.caption(sous_titre)


def requiert_resultat():
    if st.session_state.resultat is None or st.session_state.resultat["statut"] != "ok":
        st.info("Aucun résultat disponible. Lancez d'abord l'optimisation (page « Optimisation »).")
        if st.button("Lancer le scénario de base maintenant", type="primary"):
            lancer(Parametres())
            st.rerun()
        return False
    return True


def lancer(params):
    d = st.session_state.donnees
    barre = st.progress(0.0, text="Démarrage…")

    def prog(mod, frac):
        barre.progress(frac, text=f"Module {NOMS.get(mod, mod)}…" if mod in NOMS else "Terminé")

    cle = tuple(sorted(tuple(sorted(r)) for r in params.routes_fermees))
    cache = st.session_state.cache_A
    res = executer(d, params, resA=cache.get(cle), progression=prog)
    cache.setdefault(cle, res["A"])
    barre.empty()
    st.session_state.resultat = res
    return res


# --------------------------------------------------------------------------- pages
def page_accueil():
    entete("Chaîne logistique d'un fabricant de boissons",
           "Projet de Recherche Opérationnelle · PL, PLNE et PLM reliés dans un même outil")
    st.write(
        "L'entreprise fabrique trois boissons dans deux usines, les stocke dans des entrepôts à choisir "
        "parmi huit sites candidats, puis livre des clients (grandes surfaces, grossistes, hôtels) "
        "dans toute la Tunisie. **Chaque module résout un problème d'optimisation avec Gurobi, et "
        "son résultat devient la donnée d'entrée du suivant.**")
    st.markdown("""
<div class="chaine">
 <div class="module"><b>A · Réseau routier</b>PLNE<br><small>Plus courts chemins entre villes</small></div><div class="fleche">→</div>
 <div class="module"><b>B · Localisation</b>PLNE + flux continus<br><small>Quels entrepôts ouvrir, qui sert qui</small></div><div class="fleche">→</div>
 <div class="module"><b>C1 · Mélange</b>PL<br><small>Recette de coût minimal</small></div><div class="fleche">→</div>
 <div class="module"><b>C2 · Production</b>PLM<br><small>Plan sur 12 semaines, lancements</small></div><div class="fleche">→</div>
 <div class="module"><b>D · Tournées</b>PLNE<br><small>Itinéraires des camions</small></div>
</div>""", unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Ce que transmet chaque module")
        st.markdown(
            "- **A → B, D** : matrice des distances routières\n"
            "- **B → C1** : volumes hebdomadaires par produit\n"
            "- **B → C2** : demande par usine et par produit (selon les flux usine → entrepôt)\n"
            "- **C1 → C2** : coût des matières par kL de produit\n"
            "- **B → D** : entrepôts ouverts et clients de chacun")
    with c2:
        st.subheader("Mode d'emploi")
        st.markdown(
            "1. **Données** : consultez ou importez vos fichiers (CSV, Excel, JSON)\n"
            "2. **Optimisation** : réglez les hypothèses puis lancez\n"
            "3. **Carte** et **Tableau de bord** : lisez les résultats\n"
            "4. **Scénarios** : comparez plusieurs hypothèses\n"
            "5. **Export** : téléchargez tableaux et résultats")
    st.divider()
    if st.button("Lancer le scénario de base", type="primary"):
        res = lancer(Parametres())
        if res["statut"] == "ok":
            st.success("Optimisation terminée : ouvrez « Tableau de bord » ou « Carte ».")
        else:
            st.error(f"Échec au module {res['erreur'][0]} : {res['erreur'][1]}")
    r = st.session_state.resultat
    if r and r["statut"] == "ok":
        k = r["kpi"]
        a, b, c, e = st.columns(4)
        a.metric("Coût total", tnd(k["cout_total"]))
        b.metric("Entrepôts ouverts", k["nb_entrepots"])
        c.metric("Taux de service", f"{k['taux_service'] * 100:.1f} %")
        e.metric("Marge", tnd(k["marge"]))


def page_donnees():
    d = st.session_state.donnees
    entete("Données", f"Source actuelle : {st.session_state.source}")
    with st.expander("Importer vos propres données", expanded=False):
        st.write("Importez des fichiers CSV (un par table, nommés comme la table, par exemple "
                 "`clients.csv`), un classeur Excel (une feuille par table) ou un fichier JSON. "
                 "Les tables non importées restent celles chargées actuellement.")
        fichiers = st.file_uploader("Fichiers", type=["csv", "xlsx", "xls", "json"],
                                    accept_multiple_files=True)
        c1, c2 = st.columns(2)
        if c1.button("Importer", disabled=not fichiers):
            try:
                nouv, msgs = dl.charger_fichiers(fichiers, base=d)
                pb = [m for n, m in dl.valider(nouv) if n == "erreur"]
                for m in msgs:
                    st.write("• " + m)
                if pb:
                    st.error("Import refusé :\n\n" + "\n".join("- " + m for m in pb))
                else:
                    st.session_state.donnees = nouv
                    st.session_state.source = "Données importées (" + ", ".join(f.name for f in fichiers) + ")"
                    st.session_state.resultat = None
                    st.session_state.res_scenarios = None
                    st.session_state.cache_A = {}
                    st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(str(e))
        if c2.button("Revenir au jeu d'exemple"):
            st.session_state.donnees = dl.charger_dossier(DOSSIER_DONNEES)
            st.session_state.source = "Jeu de données d'exemple (dossier data/)"
            st.session_state.resultat = None
            st.session_state.res_scenarios = None
            st.session_state.cache_A = {}
            st.rerun()
        st.download_button("Télécharger les données actuelles (Excel, modèle d'import)",
                           dl.exporter_modele_excel(d), "donnees_modele.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    problemes = dl.valider(d)
    if not problemes:
        st.success("Validation : aucune anomalie.")
    for niveau, msg in problemes:
        (st.error if niveau == "erreur" else st.warning)(msg)

    t1, t2 = st.columns([1, 3])
    with t1:
        nom = st.radio("Table", list(dl.COLONNES), format_func=lambda n: f"{n} ({len(d.tables[n])})")
    with t2:
        st.caption(dl.DESCRIPTIONS[nom])
        st.dataframe(d.tables[nom], width='stretch', hide_index=True, height=420)
        if nom == "clients":
            st.map(d.clients.rename(columns={"lat": "latitude", "lon": "longitude"}),
                   size=60, zoom=5)


def widgets_parametres():
    d = st.session_state.donnees
    P = d.p
    ids_ent = list(d.entrepots["id"])
    noms_ent = dict(zip(d.entrepots["id"], d.entrepots["nom"]))
    nom_mat = dict(zip(d.matieres["id"], d.matieres["nom"]))
    villes = dict(zip(d.villes["id"], d.villes["nom"]))
    routes = [f"{r.origine}–{r.destination}" for r in d.routes.itertuples()]

    t1, t2, t3, t4 = st.tabs(["Demande et coûts", "Réseau d'entrepôts", "Production", "Livraisons"])
    with t1:
        c1, c2, c3 = st.columns(3)
        fd = c1.slider("Demande des clients", 0.5, 1.6, 1.0, 0.05, format="×%.2f")
        ft = c2.slider("Coûts de transport", 0.5, 2.0, 1.0, 0.05, format="×%.2f")
        fp = c3.slider("Prix de toutes les matières", 0.5, 2.0, 1.0, 0.05, format="×%.2f")
        spec = st.multiselect("Matières dont le prix évolue séparément", [m for m in nom_mat if m != "M1"],
                              format_func=lambda m: nom_mat[m])
        prix_spec = {}
        if spec:
            cols = st.columns(len(spec))
            for col, m in zip(cols, spec):
                prix_spec[m] = col.slider(nom_mat[m], 0.5, 2.5, 1.0, 0.05, format="×%.2f", key=f"ps_{m}")
    with t2:
        c1, c2, c3 = st.columns(3)
        budget = c1.number_input("Budget d'ouverture (TND)", 0, 200000,
                                 int(P.get("budget_entrepots_tnd", 60000)), 1000)
        nmax = c2.number_input("Nombre maximal d'entrepôts", 1, len(ids_ent),
                               int(P.get("max_entrepots", 5)))
        dmax = c3.number_input("Distance de service maximale (km)", 50, 1000,
                               int(P.get("distance_service_max_km", 220)), 10)
        c1, c2 = st.columns(2)
        fermes = c1.multiselect("Entrepôts en panne (fermés)", ids_ent, format_func=lambda e: noms_ent[e])
        forces = c2.multiselect("Entrepôts dont l'ouverture est imposée",
                                [e for e in ids_ent if e not in fermes], format_func=lambda e: noms_ent[e])
        fc = st.slider("Capacité des entrepôts", 0.5, 1.5, 1.0, 0.05, format="×%.2f")
    with t3:
        fu = st.slider("Heures de production disponibles", 0.5, 1.3, 1.0, 0.05, format="×%.2f")
    with t4:
        c1, c2, c3 = st.columns(3)
        ref = c1.radio("Semaine de référence", ["pointe", "moyenne"],
                       format_func=lambda s: "Semaine de pointe" if s == "pointe" else "Semaine moyenne",
                       horizontal=True)
        fen = c2.checkbox("Respecter les fenêtres de livraison", True)
        tl = c3.number_input("Temps de calcul max par entrepôt (s)", 2, 120, 15)
        rf = st.multiselect("Routes coupées", routes,
                            format_func=lambda r: " – ".join(villes[v] for v in r.split("–")))
    return Parametres(
        nom="Personnalisé", description="Hypothèses saisies dans l'interface",
        facteur_demande=fd, facteur_transport=ft, facteur_prix_matieres=fp,
        prix_matieres_specifiques=prix_spec, budget_entrepots=float(budget), max_entrepots=int(nmax),
        distance_service_max=float(dmax), entrepots_fermes=fermes, entrepots_forces=forces,
        facteur_capacite_entrepot=fc, facteur_capacite_usine=fu, semaine_reference=ref,
        fenetres_temps=fen, temps_limite_tournees=float(tl),
        routes_fermees=[r.split("–") for r in rf])


def page_optimisation():
    entete("Optimisation", "Réglez les hypothèses puis lancez la chaîne de modules A → B → C1 → C2 → D")
    params = widgets_parametres()
    if st.button("Lancer l'optimisation", type="primary"):
        res = lancer(params)
        if res["statut"] != "ok":
            st.error(f"**Échec au module {res['erreur'][0]}** — {res['erreur'][1]}")
        else:
            st.success(f"Optimisation terminée en {res['temps_s']:.1f} s.")
    r = st.session_state.resultat
    if r is None:
        return
    if r["statut"] != "ok":
        st.error(f"Dernier lancement : échec au module {r['erreur'][0]} — {r['erreur'][1]}")
        return
    st.divider()
    st.subheader("Résultats par module")
    d = st.session_state.donnees
    onglets = st.tabs([NOMS[m] for m in ("A", "B", "C1", "C2", "D")])
    with onglets[0]:
        A = r["A"]
        a, b, c = st.columns(3)
        a.metric("Plus courts chemins résolus", A["nb_resolutions"])
        b.metric("Arcs du réseau", A["nb_arcs"])
        c.metric("Temps de calcul", f"{A['temps_s']:.2f} s")
        noms = dict(zip(d.villes["id"], d.villes["nom"]))
        mat = A["dist"].rename(index=noms, columns=noms)
        st.caption("Distance routière la plus courte entre chaque couple de villes (km)")
        st.dataframe(mat.round(0), width='stretch')
        s1, s2 = st.columns(2)
        o = s1.selectbox("Origine", list(noms), format_func=lambda v: noms[v], index=0)
        t = s2.selectbox("Destination", list(noms), format_func=lambda v: noms[v], index=len(noms) - 1)
        if o != t:
            from src.module_a_reseau import chemin
            ch = chemin(A, o, t)
            st.write(f"**{' → '.join(noms[v] for v in ch)}** · {A['dist'].loc[o, t]:.0f} km")
    with onglets[1]:
        B = r["B"]
        a, b, c, e = st.columns(4)
        a.metric("Entrepôts ouverts", len(B["ouverts"]))
        b.metric("Coût du réseau (modèle B)", tnd(B["objectif"]))
        c.metric("Variables / contraintes", f"{B['nb_variables']} / {B['nb_contraintes']}")
        e.metric("Statut", B["statut"])
        g1, g2 = st.columns(2)
        g1.plotly_chart(viz.fig_entrepots(B["entrepots"]), width='stretch')
        g2.plotly_chart(viz.fig_affectation(B["affectation"], list(d.entrepots["id"])),
                        width='stretch')
        st.caption("Entrepôts")
        st.dataframe(B["entrepots"], width='stretch', hide_index=True)
        st.caption("Affectation des clients")
        st.dataframe(B["affectation"], width='stretch', hide_index=True)
        st.caption("Flux usine → entrepôt (volume sur l'horizon)")
        st.dataframe(B["flux"], width='stretch', hide_index=True)
    with onglets[2]:
        C1 = r["C1"]
        nm = dict(zip(d.produits["id"], d.produits["nom"]))
        nmat = dict(zip(d.matieres["id"], d.matieres["nom"]))
        cols = st.columns(len(C1["cout_par_kl"]))
        for col, (k, v) in zip(cols, C1["cout_par_kl"].items()):
            col.metric(f"Coût matières · {nm[k]}", f"{v:,.0f} TND/kL")
        g1, g2 = st.columns(2)
        g1.plotly_chart(viz.fig_recettes(C1["recettes"], nmat, nm), width='stretch')
        g2.plotly_chart(viz.fig_matieres(C1["consommation"]), width='stretch')
        st.caption("Respect des exigences qualité")
        q = C1["qualite"].copy()
        q["conforme"] = (q["valeur"] >= q["min"] - 1e-6) & (q["valeur"] <= q["max"] + 1e-6)
        st.dataframe(q, width='stretch', hide_index=True)
        st.caption("Matières : consommation, achats au comptant et valeur marginale d'un kg de stock en plus")
        st.dataframe(C1["consommation"], width='stretch', hide_index=True)
    with onglets[3]:
        C2 = r["C2"]
        nm = dict(zip(d.produits["id"], d.produits["nom"]))
        nu = dict(zip(d.usines["id"], d.usines["nom"]))
        a, b, c, e = st.columns(4)
        a.metric("Coût du plan", tnd(C2["objectif"]))
        b.metric("Lancements", C2["nb_lancements"])
        c.metric("Taux de service", f"{C2['taux_service'] * 100:.1f} %")
        e.metric("Écart d'optimalité", f"{C2['ecart_mip'] * 100:.2f} %")
        usine = st.selectbox("Usine", ["Toutes"] + list(nu), format_func=lambda u: "Toutes les usines" if u == "Toutes" else nu[u])
        plan = C2["plan"] if usine == "Toutes" else C2["plan"][C2["plan"]["usine"] == usine]
        g1, g2 = st.columns(2)
        g1.plotly_chart(viz.fig_production(plan, nm), width='stretch')
        g2.plotly_chart(viz.fig_stocks(plan, nm), width='stretch')
        st.plotly_chart(viz.fig_heures(C2["capacite"], nu), width='stretch')
        st.dataframe(plan, width='stretch', hide_index=True, height=300)
    with onglets[4]:
        D = r["D"]
        a, b, c, e = st.columns(4)
        a.metric("Tournées", D["nb_tournees"])
        b.metric("Distance (semaine de réf.)", f"{D['distance_hebdo_km']:,.0f} km")
        c.metric("Coût (semaine de réf.)", tnd(D["cout_hebdo_tnd"]))
        e.metric("Sous-traitance", int(D["resume"]["sous_traitance"].sum()))
        for msg in D["avertissements"]:
            st.warning(msg)
        st.dataframe(D["resume"], width='stretch', hide_index=True)
        t = D["tournees"].copy()
        t["clients"] = t["clients"].apply(lambda v: " → ".join(v))
        st.dataframe(t.drop(columns=["chemin_villes"]), width='stretch', hide_index=True)
        st.caption("Détail des étapes (horaires, départ 08:00)")
        st.dataframe(D["etapes"], width='stretch', hide_index=True)


def page_carte():
    entete("Carte du réseau", "Entrepôts retenus, clients et tournées de la semaine de référence")
    if not requiert_resultat():
        return
    r = st.session_state.resultat
    d = st.session_state.donnees
    c1, c2 = st.columns(2)
    tour = c1.checkbox("Afficher les tournées", True)
    rout = c2.checkbox("Afficher le réseau routier", True)
    onglet_schema, onglet_carte = st.tabs(["Vue schématique", "Carte interactive (fond OpenStreetMap)"])
    with onglet_schema:
        st.plotly_chart(viz.fig_carte_schema(d, r["B"], r["D"], tour, rout), width="stretch")
        st.caption("Carré noir : entrepôt ouvert · cercle blanc : site non retenu · points colorés : "
                   "clients, couleur de leur entrepôt · traits colorés : tournées")
    with onglet_carte:
        st.caption("Le fond de carte demande une connexion Internet. "
                   "Sans connexion, utilisez la vue schématique.")
        m = viz.carte(d, r["A"], r["B"], r["D"], tour, rout)
        st_folium(m, height=620, use_container_width=True, returned_objects=[])


def page_dashboard():
    entete("Tableau de bord", f"Scénario : {st.session_state.resultat['params'].nom}"
           if st.session_state.resultat else None)
    if not requiert_resultat():
        return
    r = st.session_state.resultat
    k = r["kpi"]
    d = st.session_state.donnees
    a, b, c, e = st.columns(4)
    a.metric("Coût total (12 sem.)", tnd(k["cout_total"]))
    b.metric("Marge", tnd(k["marge"]), f"{k['marge_pct'] * 100:.1f} % du revenu")
    c.metric("Coût par kL", f"{k['cout_par_kl']:,.0f} TND")
    e.metric("Taux de service", f"{k['taux_service'] * 100:.1f} %")
    a, b, c, e = st.columns(4)
    a.metric("Entrepôts ouverts", k["nb_entrepots"], ", ".join(k["entrepots_ouverts"]), delta_color="off")
    b.metric("Utilisation des entrepôts", f"{k['utilisation_entrepots'] * 100:.0f} %")
    c.metric("Remplissage des camions", f"{k['taux_remplissage'] * 100:.0f} %")
    e.metric("CO₂ des livraisons", f"{k['co2_tonnes']:.1f} t")
    g1, g2 = st.columns([3, 2])
    g1.plotly_chart(viz.fig_couts(k["cout_par_poste"]), width='stretch')
    nm = dict(zip(d.produits["id"], d.produits["nom"]))
    g2.plotly_chart(viz.fig_stocks(r["C2"]["plan"], nm), width='stretch')
    g1, g2 = st.columns(2)
    g1.plotly_chart(viz.fig_production(r["C2"]["plan"], nm), width='stretch')
    g2.plotly_chart(viz.fig_entrepots(r["B"]["entrepots"]), width='stretch')
    with st.expander("Voir les chiffres du coût en tableau"):
        st.dataframe(pd.DataFrame(list(k["cout_par_poste"].items()), columns=["Poste", "TND"]),
                     hide_index=True, width='stretch')


def page_scenarios():
    entete("Scénarios", "Comparez plusieurs hypothèses sur les mêmes données")
    predef = sc.scenarios_predefinis()
    noms = [p.nom for p in predef]
    choix = st.multiselect("Scénarios prédéfinis à exécuter", noms, default=noms)
    for p in predef:
        if p.nom in choix:
            st.caption(f"**{p.nom}** : {p.description}")
    with st.expander("Ajouter un scénario personnalisé"):
        c1, c2, c3, c4 = st.columns(4)
        nom = c1.text_input("Nom", "Mon scénario")
        fd = c2.slider("Demande", 0.5, 1.6, 1.0, 0.05, key="sc_fd", format="×%.2f")
        ft = c3.slider("Transport", 0.5, 2.0, 1.0, 0.05, key="sc_ft", format="×%.2f")
        fp = c4.slider("Prix matières", 0.5, 2.0, 1.0, 0.05, key="sc_fp", format="×%.2f")
        ids = list(st.session_state.donnees.entrepots["id"])
        fermes = st.multiselect("Entrepôts en panne", ids, key="sc_f")
        perso = Parametres(nom=nom, description="Scénario personnalisé", facteur_demande=fd,
                           facteur_transport=ft, facteur_prix_matieres=fp, entrepots_fermes=fermes)
        ajouter = st.checkbox("Inclure ce scénario", False)
    liste = [p for p in predef if p.nom in choix] + ([perso] if ajouter else [])
    if st.button("Comparer les scénarios", type="primary", disabled=not liste):
        barre = st.progress(0.0, text="Démarrage…")
        res = sc.executer_scenarios(st.session_state.donnees, liste,
                                    lambda n, f: barre.progress(f, text=f"Scénario : {n}"))
        barre.empty()
        st.session_state.res_scenarios = res
    res = st.session_state.res_scenarios
    if not res:
        return
    df = sc.tableau_comparaison(res)
    echecs = df[df["Statut"] != "Optimal"]
    for _, row in echecs.iterrows():
        detail = row.get("Détail")
        st.warning(f"**{row['Scénario']}** : {row['Statut']}"
                   + (f" — {detail}" if isinstance(detail, str) else ""))
    ok = df[df["Statut"] == "Optimal"]
    if ok.empty:
        return
    st.subheader("Synthèse")
    aff = sc.ecarts_vs_base(ok)
    colonnes = [c for c in ["Scénario", "Coût total (TND)", "Δ Coût total (%)", "Marge (TND)",
                            "Coût / kL (TND)", "Entrepôts ouverts", "Tournées / sem.",
                            "Distance livraison (km)", "Heures sup.", "CO2 (t)"] if c in aff]
    st.dataframe(aff[colonnes].round(1), width='stretch', hide_index=True)
    g1, g2 = st.columns(2)
    g1.plotly_chart(viz.fig_comparaison(ok, "Coût total (TND)"), width='stretch')
    g2.plotly_chart(viz.fig_comparaison(ok, "Marge (TND)"), width='stretch')
    st.plotly_chart(viz.fig_couts_scenarios(res), width='stretch')
    g1, g2 = st.columns(2)
    g1.plotly_chart(viz.fig_comparaison(ok, "Distance livraison (km)"), width='stretch')
    g2.plotly_chart(viz.fig_comparaison(ok, "Heures sup.", format_axe=",.0f"), width='stretch')
    st.download_button("Télécharger la comparaison (CSV)", df.to_csv(index=False).encode("utf-8-sig"),
                       "comparaison_scenarios.csv", "text/csv")
    choix_carte = st.selectbox("Afficher un scénario sur la carte", list(ok["Scénario"]))
    r = res[choix_carte]
    st_folium(viz.carte(st.session_state.donnees, r["A"], r["B"], r["D"]), height=480,
              use_container_width=True, returned_objects=[], key="carte_scen")


def page_export():
    entete("Export", "Téléchargez les résultats du dernier scénario exécuté")
    if not requiert_resultat():
        return
    r = st.session_state.resultat
    d = st.session_state.donnees
    nom = r["params"].nom.replace(" ", "_")
    c1, c2, c3 = st.columns(3)
    c1.download_button("Excel (toutes les tables)", exporter_excel(d, r), f"resultats_{nom}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    c2.download_button("CSV (archive ZIP)", exporter_csv_zip(d, r), f"resultats_{nom}.zip",
                       "application/zip")
    c3.download_button("JSON", exporter_json(d, r), f"resultats_{nom}.json", "application/json")
    st.divider()
    tables = tables_resultats(d, r)
    t = st.selectbox("Aperçu d'une table", list(tables))
    st.dataframe(tables[t], width='stretch', hide_index=True)


# --------------------------------------------------------------------------- navigation
PAGES = {
    "Accueil": page_accueil, "Données": page_donnees, "Optimisation": page_optimisation,
    "Carte": page_carte, "Tableau de bord": page_dashboard, "Scénarios": page_scenarios,
    "Export": page_export,
}

init()
with st.sidebar:
    st.markdown("### 🚚 Chaîne logistique")
    page = st.radio("Navigation", list(PAGES), label_visibility="collapsed")
    st.divider()
    r = st.session_state.resultat
    if r and r["statut"] == "ok":
        st.caption(f"Dernier résultat : **{r['params'].nom}**")
        st.caption(f"Coût total : {tnd(r['kpi']['cout_total'])}")
    else:
        st.caption("Aucun résultat pour l'instant")
    st.caption(st.session_state.source)
PAGES[page]()
