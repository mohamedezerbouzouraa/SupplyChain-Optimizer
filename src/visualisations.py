"""Graphiques Plotly et carte Folium (palette catégorielle validée, ordre fixe)."""
import folium
import pandas as pd
import plotly.graph_objects as go

SERIE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXTE, TEXTE_2, GRILLE = "#191919", "#666666", "#e6e6e6"
SEQ = "#257de0"


def _mise_en_page(fig, titre=None, hauteur=380, legende=True):
    fig.update_layout(
        title=dict(text=titre, font=dict(size=15, color=TEXTE), x=0, xanchor="left",
                   y=0.98, yanchor="top") if titre else None,
        height=hauteur, margin=dict(l=10, r=10, t=(85 if legende else 50) if titre else 20, b=10),
        paper_bgcolor="white", plot_bgcolor="white",
        font=dict(color=TEXTE_2, size=12), showlegend=legende,
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0),
        hoverlabel=dict(bgcolor="white", font_color=TEXTE))
    fig.update_xaxes(gridcolor=GRILLE, zeroline=False, linecolor=GRILLE)
    fig.update_yaxes(gridcolor=GRILLE, zeroline=False, linecolor=GRILLE)
    return fig


def couleur_entite(identifiant, ordre):
    """La couleur suit l'entité (jamais son rang dans un tri)."""
    return SERIE[ordre.index(identifiant) % len(SERIE)]


# --------------------------------------------------------------------------- coûts
def fig_couts(cout_par_poste, titre="Répartition des coûts sur l'horizon (TND)"):
    s = pd.Series(cout_par_poste).sort_values()
    s = s[s > 0]
    fig = go.Figure(go.Bar(
        x=s.values, y=s.index, orientation="h", marker=dict(color=SEQ, cornerradius=4),
        hovertemplate="%{y}<br><b>%{x:,.0f} TND</b><extra></extra>"))
    fig.update_xaxes(tickformat=",.0f")
    return _mise_en_page(fig, titre, hauteur=380, legende=False)


# --------------------------------------------------------------------------- localisation
def fig_entrepots(tab):
    t = tab.copy()
    t["lib"] = t["nom"].str.replace("Entrepôt ", "", regex=False)
    ouv = t[t["ouvert"]]
    fig = go.Figure()
    fig.add_bar(x=ouv["lib"], y=ouv["capacite_kl_semaine"], name="Capacité (kL/sem)",
                marker=dict(color="#d9d9d9", cornerradius=4),
                hovertemplate="%{x}<br>Capacité %{y:.0f} kL/sem<extra></extra>")
    fig.add_bar(x=ouv["lib"], y=ouv["charge_pointe_kl"], name="Charge en semaine de pointe",
                marker=dict(color=SERIE[0], cornerradius=4),
                hovertemplate="%{x}<br>Charge %{y:.1f} kL/sem<extra></extra>")
    fig.update_layout(barmode="overlay")
    fig.update_yaxes(title="kL / semaine")
    return _mise_en_page(fig, "Capacité et charge des entrepôts ouverts", 340)


def fig_affectation(aff, entrepots_ordre):
    d = aff.groupby("entrepot_nom")["volume_horizon_kl"].sum().sort_values()
    couleurs = []
    inv = {r.entrepot_nom: r.entrepot for r in aff.drop_duplicates("entrepot").itertuples()}
    for nom in d.index:
        couleurs.append(couleur_entite(inv[nom], entrepots_ordre))
    fig = go.Figure(go.Bar(x=d.values, y=d.index, orientation="h",
                           marker=dict(color=couleurs, cornerradius=4),
                           hovertemplate="%{y}<br>%{x:,.0f} kL sur l'horizon<extra></extra>"))
    fig.update_xaxes(title="Volume servi sur l'horizon (kL)")
    return _mise_en_page(fig, "Volume servi par entrepôt", 300, legende=False)


# --------------------------------------------------------------------------- production
def fig_production(plan, noms_produits, usine=None):
    p = plan if usine is None else plan[plan["usine"] == usine]
    g = p.groupby(["produit", "semaine"])[["production_kl", "demande_kl", "stock_fin_kl"]].sum().reset_index()
    fig = go.Figure()
    for n, (pid, nom) in enumerate(noms_produits.items()):
        sub = g[g["produit"] == pid]
        fig.add_bar(x=sub["semaine"], y=sub["production_kl"], name=nom,
                    marker=dict(color=SERIE[n % len(SERIE)]),
                    hovertemplate=f"{nom}<br>Semaine %{{x}} : %{{y:.1f}} kL<extra></extra>")
    dem = g.groupby("semaine")["demande_kl"].sum()
    fig.add_scatter(x=dem.index, y=dem.values, name="Demande totale", mode="lines+markers",
                    line=dict(color=TEXTE, width=2), marker=dict(size=7, line=dict(color="white", width=2)),
                    hovertemplate="Demande semaine %{x} : %{y:.1f} kL<extra></extra>")
    fig.update_layout(barmode="stack", bargap=0.25)
    fig.update_xaxes(title="Semaine", dtick=1)
    fig.update_yaxes(title="kL")
    return _mise_en_page(fig, "Production hebdomadaire par produit et demande", 380)


def fig_stocks(plan, noms_produits):
    g = plan.groupby(["produit", "semaine"])["stock_fin_kl"].sum().reset_index()
    fig = go.Figure()
    for n, (pid, nom) in enumerate(noms_produits.items()):
        sub = g[g["produit"] == pid]
        fig.add_scatter(x=sub["semaine"], y=sub["stock_fin_kl"], name=nom, mode="lines+markers",
                        line=dict(color=SERIE[n % len(SERIE)], width=2),
                        marker=dict(size=7, line=dict(color="white", width=2)),
                        hovertemplate=f"{nom}<br>Semaine %{{x}} : %{{y:.1f}} kL<extra></extra>")
    fig.update_xaxes(title="Semaine", dtick=1)
    fig.update_yaxes(title="Stock de fin de semaine (kL)")
    return _mise_en_page(fig, "Évolution des stocks", 320)


def fig_heures(capacite, usines_noms):
    fig = go.Figure()
    for n, (uid, nom) in enumerate(usines_noms.items()):
        sub = capacite[capacite["usine"] == uid]
        h = sub["heures_production"] + sub["heures_lancement"]
        fig.add_scatter(x=sub["semaine"], y=h, name=nom, mode="lines+markers",
                        line=dict(color=SERIE[n % len(SERIE)], width=2),
                        marker=dict(size=7, line=dict(color="white", width=2)),
                        hovertemplate=f"{nom}<br>Semaine %{{x}} : %{{y:.1f}} h<extra></extra>")
        fig.add_scatter(x=sub["semaine"], y=sub["heures_normales"], showlegend=False, mode="lines",
                        line=dict(color=SERIE[n % len(SERIE)], width=1, dash="dot"), hoverinfo="skip")
    fig.update_xaxes(title="Semaine", dtick=1)
    fig.update_yaxes(title="Heures utilisées (pointillés : heures normales)")
    return _mise_en_page(fig, "Charge des usines", 320)


# --------------------------------------------------------------------------- mélange
def fig_recettes(recettes, noms_matieres, noms_produits):
    r = recettes.drop(columns=[c for c in recettes.columns if c == "M1"], errors="ignore")
    r = r.loc[:, (r > 1e-6).any()]
    fig = go.Figure()
    for n, pid in enumerate(r.index):
        fig.add_bar(x=[noms_matieres[c] for c in r.columns], y=r.loc[pid].values,
                    name=noms_produits[pid], marker=dict(color=SERIE[n % len(SERIE)], cornerradius=3),
                    hovertemplate=f"{noms_produits[pid]}<br>%{{x}} : %{{y:.1f}} kg/t<extra></extra>")
    fig.update_layout(barmode="group", bargap=0.25)
    fig.update_yaxes(title="kg par tonne de produit (hors eau)")
    return _mise_en_page(fig, "Recettes optimales", 340)


def fig_matieres(conso):
    c = conso[(conso["stock_kg_sem"] < 1e7)].copy()
    c["part"] = c["consommation_kg_sem"] / c["stock_kg_sem"] * 100
    c = c.sort_values("part")
    fig = go.Figure(go.Bar(
        x=c["part"], y=c["nom"], orientation="h", marker=dict(color=SEQ, cornerradius=4),
        hovertemplate="%{y}<br>%{x:.0f} % du stock contractuel<extra></extra>"))
    fig.add_vline(x=100, line=dict(color=TEXTE, width=1, dash="dash"),
                  annotation_text="stock contractuel", annotation_position="top")
    fig.update_xaxes(title="Consommation / stock hebdomadaire (%)")
    return _mise_en_page(fig, "Pression sur les stocks de matières", 340, legende=False)


# --------------------------------------------------------------------------- comparaison
def fig_comparaison(df, colonne, base="Base", titre=None, format_axe=",.0f"):
    d = df[df[colonne].notna()].copy()
    couleurs = [SERIE[0] if s == base else "#b3b3b3" for s in d["Scénario"]]
    fig = go.Figure(go.Bar(
        x=d["Scénario"], y=d[colonne], marker=dict(color=couleurs, cornerradius=4),
        hovertemplate="%{x}<br><b>%{y:,.1f}</b><extra></extra>"))
    fig.update_yaxes(tickformat=format_axe, title=colonne)
    return _mise_en_page(fig, titre or colonne, 340, legende=False)


def fig_couts_scenarios(resultats):
    postes, noms = None, []
    lignes = []
    for nom, r in resultats.items():
        if r["statut"] != "ok":
            continue
        for p, v in r["kpi"]["cout_par_poste"].items():
            lignes.append((nom, p, v))
    df = pd.DataFrame(lignes, columns=["scenario", "poste", "tnd"])
    # regroupement en 5 familles (<= 5 séries)
    fam = {
        "Ouverture des entrepôts": "Entrepôts", "Manutention": "Entrepôts",
        "Approvisionnement usines → entrepôts": "Transport",
        "Livraisons (tournées)": "Transport",
        "Matières premières": "Matières premières",
        "Conditionnement": "Production", "Lancements de production": "Production",
        "Stockage usines": "Production", "Heures supplémentaires": "Production",
        "Ventes perdues et stock de sécurité": "Pénalités",
    }
    df["famille"] = df["poste"].map(fam)
    g = df.groupby(["scenario", "famille"])["tnd"].sum().reset_index()
    fig = go.Figure()
    for n, f in enumerate(["Matières premières", "Production", "Transport", "Entrepôts", "Pénalités"]):
        sub = g[g["famille"] == f].set_index("scenario").reindex(
            [k for k, r in resultats.items() if r["statut"] == "ok"])
        fig.add_bar(x=sub.index, y=sub["tnd"], name=f, marker=dict(color=SERIE[n]),
                    hovertemplate=f"{f}<br>%{{x}} : %{{y:,.0f}} TND<extra></extra>")
    fig.update_layout(barmode="stack", bargap=0.3)
    fig.update_yaxes(tickformat=",.0f", title="TND")
    return _mise_en_page(fig, "Coûts par famille et par scénario", 400)


# --------------------------------------------------------------------------- vue schématique
def fig_carte_schema(donnees, resB, resD=None, afficher_tournees=True, afficher_routes=True):
    """Carte sans fond de tuiles (fonctionne hors ligne) : routes, entrepôts, clients, tournées."""
    coord = donnees.ville_coord()
    ent = donnees.entrepots.set_index("id")
    cli = donnees.clients.set_index("id")
    ordre = list(donnees.entrepots["id"])
    ouverts = set(resB["ouverts"])
    aff = resB["affectation"].set_index("client")
    fig = go.Figure()

    if afficher_routes:
        xs, ys = [], []
        for r in donnees.routes.itertuples():
            (la1, lo1), (la2, lo2) = coord[r.origine], coord[r.destination]
            xs += [lo1, lo2, None]
            ys += [la1, la2, None]
        fig.add_scatter(x=xs, y=ys, mode="lines", line=dict(color="#cfcfcf", width=1.5),
                        hoverinfo="skip", name="Routes", showlegend=True)
    if afficher_tournees and resD is not None and len(resD["tournees"]):
        deja = set()
        for t in resD["tournees"].itertuples():
            c = couleur_entite(t.entrepot, ordre)
            pts = [coord[v] for v in t.chemin_villes]
            fig.add_scatter(
                x=[p[1] for p in pts], y=[p[0] for p in pts], mode="lines",
                line=dict(color=c, width=4), opacity=0.85, legendgroup=t.entrepot,
                name=f"Tournées {ent.at[t.entrepot, 'nom'].replace('Entrepôt ', '')}",
                showlegend=t.entrepot not in deja,
                hovertemplate=f"{t.tournee} : {' > '.join(t.clients)}<br>{t.distance_km:.0f} km · "
                              f"remplissage {t.taux_remplissage * 100:.0f} %<extra></extra>")
            deja.add(t.entrepot)
    fig.add_scatter(
        x=[cli.at[c, "lon"] for c in cli.index], y=[cli.at[c, "lat"] for c in cli.index],
        mode="markers", name="Clients",
        marker=dict(size=9, color=[couleur_entite(aff.at[c, "entrepot"], ordre) for c in cli.index],
                    line=dict(color="white", width=1.5)),
        text=[f"{cli.at[c, 'nom']} → {aff.at[c, 'entrepot_nom']}" for c in cli.index],
        hovertemplate="%{text}<extra></extra>")
    nc = [j for j in ent.index if j not in ouverts]
    if nc:
        fig.add_scatter(x=[coord[ent.at[j, "ville"]][1] for j in nc],
                        y=[coord[ent.at[j, "ville"]][0] for j in nc], mode="markers",
                        name="Site non retenu",
                        marker=dict(size=12, color="white", line=dict(color="#9e9e9e", width=2)),
                        text=[ent.at[j, "nom"] for j in nc], hovertemplate="%{text}<extra></extra>")
    op = [j for j in ent.index if j in ouverts]
    fig.add_scatter(x=[coord[ent.at[j, "ville"]][1] for j in op],
                    y=[coord[ent.at[j, "ville"]][0] for j in op], mode="markers+text",
                    name="Entrepôt ouvert", textposition="top center",
                    text=[ent.at[j, "nom"].replace("Entrepôt ", "") for j in op],
                    marker=dict(size=17, symbol="square", color=TEXTE, line=dict(color="white", width=2)),
                    hovertemplate="%{text}<extra></extra>")
    fig.update_xaxes(visible=False, scaleanchor="y", scaleratio=1.2)
    fig.update_yaxes(visible=False)
    _mise_en_page(fig, None, 640)
    fig.update_layout(legend=dict(orientation="v", yanchor="top", y=0.99, xanchor="right", x=0.99,
                                  bgcolor="rgba(255,255,255,0.85)"))
    return fig


# --------------------------------------------------------------------------- carte
def carte(donnees, resA, resB, resD=None, afficher_tournees=True, afficher_routes=True):
    coord = donnees.ville_coord()
    ent = donnees.entrepots.set_index("id")
    cli = donnees.clients.set_index("id")
    ordre = list(donnees.entrepots["id"])
    ouverts = set(resB["ouverts"])
    aff = resB["affectation"].set_index("client")

    m = folium.Map(location=[34.9, 9.7], zoom_start=6, tiles="OpenStreetMap",
                   control_scale=True)
    if afficher_routes:
        for r in donnees.routes.itertuples():
            folium.PolyLine([coord[r.origine], coord[r.destination]], weight=1.5, color="#bdbdbd",
                            opacity=0.8, tooltip=f"{r.distance_km:.0f} km").add_to(m)
    for v in donnees.villes.itertuples():
        folium.CircleMarker([v.lat, v.lon], radius=3, color="#808080", fill=True, fill_opacity=1,
                            weight=0, tooltip=v.nom).add_to(m)

    for j, r in ent.iterrows():
        lat, lon = coord[r["ville"]]
        if j in ouverts:
            c = couleur_entite(j, ordre)
            ligne = resB["entrepots"].set_index("id").loc[j]
            html = (f"<b>{r['nom']}</b><br>Ouvert · {int(ligne['nb_clients'])} clients<br>"
                    f"Utilisation en pointe : {ligne['utilisation'] * 100:.0f} %<br>"
                    f"Coût fixe : {r['cout_fixe_tnd']:,.0f} TND")
            folium.Marker([lat, lon], tooltip=html,
                          icon=folium.Icon(color="darkblue", icon="home", prefix="fa")).add_to(m)
            folium.CircleMarker([lat, lon], radius=13, color=c, weight=3, fill=False).add_to(m)
        else:
            folium.CircleMarker([lat, lon], radius=7, color="#9e9e9e", fill=True, fill_color="#ffffff",
                                fill_opacity=1, weight=2,
                                tooltip=f"{r['nom']} (non retenu)").add_to(m)

    for cid, r in cli.iterrows():
        c = couleur_entite(aff.at[cid, "entrepot"], ordre)
        folium.CircleMarker([r["lat"], r["lon"]], radius=5, color="white", weight=1.5, fill=True,
                            fill_color=c, fill_opacity=0.95,
                            tooltip=f"{r['nom']} → {aff.at[cid, 'entrepot_nom']}").add_to(m)

    if afficher_tournees and resD is not None and len(resD["tournees"]):
        for t in resD["tournees"].itertuples():
            c = couleur_entite(t.entrepot, ordre)
            pts = [coord[v] for v in t.chemin_villes]
            if len(pts) >= 2:
                folium.PolyLine(
                    pts, color=c, weight=4, opacity=0.85,
                    tooltip=f"{t.tournee} : {' > '.join(t.clients)} · {t.distance_km:.0f} km · "
                            f"remplissage {t.taux_remplissage * 100:.0f} %").add_to(m)
    return m
