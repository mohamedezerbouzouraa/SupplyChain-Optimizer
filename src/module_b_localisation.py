"""Module B - Localisation des entrepôts et affectation des clients (PLNE / PLM).

Ensembles   : I clients, J entrepôts candidats, P usines
Paramètres  : V_i  volume de l'horizon (kL)        = demande_i x somme des facteurs saisonniers
              Dp_i demande de la semaine de pointe  = demande_i x max des facteurs saisonniers
              F_j coût fixe, Cap_j capacité (kL/sem), h_j manutention (TND/kL)
              c_ij coût de livraison par kL (distance x coût/km), e_pj coût d'approvisionnement
Variables   : y_j in {0,1}   entrepôt j ouvert
              z_ij in {0,1}  client i servi par l'entrepôt j (source unique)
              f_pj >= 0      volume expédié de l'usine p vers l'entrepôt j (kL, continu)
Objectif    : min  sum_j F_j y_j + sum_ij (c_ij + h_j) V_i z_ij + sum_pj e_pj f_pj
Contraintes : (1) sum_j z_ij = 1                          chaque client est servi
              (2) z_ij <= y_j                              uniquement depuis un site ouvert
              (3) sum_i Dp_i z_ij <= Cap_j y_j             capacité en semaine de pointe
              (4) sum_j F_j y_j <= Budget                  budget d'ouverture
              (5) Nmin <= sum_j y_j <= Nmax                nombre de sites
              (6) z_ij = 0 si d_ij > Dmax                  distance de service
              (7) sum_p f_pj = sum_i V_i z_ij              conservation du flux
              (8) sum_j f_pj <= CapUsine_p                 capacité des usines
              (9) y_j = 0 (panne) / y_j = 1 (ouverture imposée)
Les sorties alimentent C1 (volumes par produit), C2 (demande par usine) et D (clients par site).
"""
import time

import gurobipy as gp
import pandas as pd
from gurobipy import GRB

from .module_a_reseau import creer_env, distance


def capacite_usine_horizon(donnees, params):
    """Capacité d'une usine sur l'horizon (kL), heures supplémentaires comprises."""
    H = donnees.horizon
    out = {}
    for u in donnees.usines.itertuples():
        heures = u.heures_semaine * params.facteur_capacite_usine + u.heures_sup_max
        out[u.id] = 0.9 * heures * u.debit_kl_h * H
    return out


def resoudre_localisation(donnees, resA, params, log=None):
    t0 = time.time()
    P = donnees.p
    dloc = P.get("distance_locale_km", 4.0)
    saison = donnees.saisonnalite["facteur"]
    somme_s, pic_s = float(saison.sum()), float(saison.max())

    clients = donnees.clients.set_index("id")
    entrepots = donnees.entrepots.set_index("id")
    usines = donnees.usines.set_index("id")
    I, J, U = list(clients.index), list(entrepots.index), list(usines.index)

    dem_ref = donnees.demande_par_client() * params.facteur_demande
    V = dem_ref * somme_s
    Dp = dem_ref * pic_s

    budget = params.budget_entrepots if params.budget_entrepots is not None \
        else P.get("budget_entrepots_tnd", 1e12)
    nmax = params.max_entrepots if params.max_entrepots is not None \
        else int(P.get("max_entrepots", len(J)))
    nmin = params.min_entrepots if params.min_entrepots is not None \
        else int(P.get("min_entrepots", 1))
    dmax = params.distance_service_max if params.distance_service_max is not None \
        else P.get("distance_service_max_km", 1e9)
    fermes = {e for e in params.entrepots_fermes if e in entrepots.index}
    forces = {e for e in params.entrepots_forces if e in entrepots.index}

    c_liv = P["cout_km_livraison_tnd_kl_km"] * params.facteur_transport
    c_app = P["cout_km_approvisionnement_tnd_kl_km"] * params.facteur_transport

    d_ij = {(i, j): distance(resA, clients.at[i, "ville"], entrepots.at[j, "ville"], dloc)
            for i in I for j in J}
    d_pj = {(p, j): distance(resA, usines.at[p, "ville"], entrepots.at[j, "ville"], dloc)
            for p in U for j in J}
    cap_u = capacite_usine_horizon(donnees, params)

    m = gp.Model("module_B_localisation", env=creer_env())
    y = m.addVars(J, vtype=GRB.BINARY, name="y")
    z = m.addVars(I, J, vtype=GRB.BINARY, name="z")
    f = m.addVars(U, J, lb=0.0, name="f")

    fixe = gp.quicksum(entrepots.at[j, "cout_fixe_tnd"] * y[j] for j in J)
    liv = gp.quicksum((c_liv * d_ij[i, j] + entrepots.at[j, "cout_manutention_tnd_kl"])
                      * V[i] * z[i, j] for i in I for j in J if d_ij[i, j] < 1e12)
    app = gp.quicksum(c_app * d_pj[p, j] * f[p, j] for p in U for j in J)
    m.setObjective(fixe + liv + app, GRB.MINIMIZE)

    for i in I:
        m.addConstr(z.sum(i, "*") == 1, name=f"servi_{i}")
    for i in I:
        for j in J:
            m.addConstr(z[i, j] <= y[j], name=f"lien_{i}_{j}")
            if d_ij[i, j] > dmax:
                m.addConstr(z[i, j] == 0, name=f"portee_{i}_{j}")
    for j in J:
        cap_j = entrepots.at[j, "capacite_kl_semaine"] * params.facteur_capacite_entrepot
        m.addConstr(gp.quicksum(Dp[i] * z[i, j] for i in I) <= cap_j * y[j], name=f"cap_{j}")
        m.addConstr(f.sum("*", j) == gp.quicksum(V[i] * z[i, j] for i in I), name=f"flux_{j}")
    for p in U:
        m.addConstr(f.sum(p, "*") <= cap_u[p], name=f"cap_usine_{p}")
    m.addConstr(gp.quicksum(entrepots.at[j, "cout_fixe_tnd"] * y[j] for j in J) <= budget,
                name="budget")
    m.addConstr(y.sum() <= nmax, name="nmax")
    m.addConstr(y.sum() >= nmin, name="nmin")
    for j in fermes:
        m.addConstr(y[j] == 0, name=f"panne_{j}")
    for j in forces - fermes:
        m.addConstr(y[j] == 1, name=f"force_{j}")
    m.setParam("MIPGap", 1e-4)
    m.setParam("TimeLimit", 60)
    m.optimize()

    res = {"temps_s": time.time() - t0, "nb_variables": m.NumVars,
           "nb_contraintes": m.NumConstrs}
    if m.SolCount == 0:
        res.update(statut="infaisable" if m.Status in (GRB.INFEASIBLE, GRB.INF_OR_UNBD)
                   else "aucune_solution",
                   message="Aucun plan de localisation ne respecte les contraintes "
                           "(budget, capacités, nombre de sites, pannes, distance de service). "
                           "Assouplissez une hypothèse.")
        return res

    ouverts = [j for j in J if y[j].X > 0.5]
    aff = []
    for i in I:
        j = next(j for j in J if z[i, j].X > 0.5)
        aff.append({
            "client": i, "client_nom": clients.at[i, "nom"], "ville_client": clients.at[i, "ville"],
            "entrepot": j, "entrepot_nom": entrepots.at[j, "nom"],
            "distance_km": d_ij[i, j], "demande_kl_semaine": float(dem_ref[i]),
            "demande_pointe_kl": float(Dp[i]), "volume_horizon_kl": float(V[i]),
        })
    aff = pd.DataFrame(aff)

    flux = []
    for p in U:
        for j in J:
            v = f[p, j].X
            if v > 1e-6:
                flux.append({"usine": p, "usine_nom": usines.at[p, "nom"], "entrepot": j,
                             "entrepot_nom": entrepots.at[j, "nom"], "volume_horizon_kl": v,
                             "distance_km": d_pj[p, j], "cout_tnd": c_app * d_pj[p, j] * v})
    flux = pd.DataFrame(flux, columns=["usine", "usine_nom", "entrepot", "entrepot_nom",
                                       "volume_horizon_kl", "distance_km", "cout_tnd"])

    lignes = []
    for j in J:
        sous = aff[aff["entrepot"] == j]
        charge_pic = float(sous["demande_pointe_kl"].sum())
        cap_j = entrepots.at[j, "capacite_kl_semaine"] * params.facteur_capacite_entrepot
        lignes.append({
            "id": j, "nom": entrepots.at[j, "nom"], "ville": entrepots.at[j, "ville"],
            "ouvert": j in ouverts, "cout_fixe_tnd": float(entrepots.at[j, "cout_fixe_tnd"]),
            "capacite_kl_semaine": cap_j, "charge_pointe_kl": charge_pic,
            "utilisation": charge_pic / cap_j if cap_j else 0.0,
            "nb_clients": int(len(sous)), "volume_horizon_kl": float(sous["volume_horizon_kl"].sum()),
        })
    tab_ent = pd.DataFrame(lignes)

    cout_fixe = float(sum(entrepots.at[j, "cout_fixe_tnd"] for j in ouverts))
    cout_manut = float(sum(entrepots.at[r["entrepot"], "cout_manutention_tnd_kl"]
                           * r["volume_horizon_kl"] for _, r in aff.iterrows()))
    cout_liv = float(sum(c_liv * r["distance_km"] * r["volume_horizon_kl"]
                         for _, r in aff.iterrows()))
    cout_app = float(flux["cout_tnd"].sum()) if len(flux) else 0.0

    dem_prod = donnees.demande_par_client_produit().mul(params.facteur_demande)
    aff_j = aff.set_index("client")["entrepot"]
    dem_entrepot_produit = dem_prod.groupby(aff_j).sum()   # kL/sem de base, par entrepôt x produit

    res.update(
        statut="optimal" if m.Status == GRB.OPTIMAL else "limite_temps",
        message="", objectif=float(m.ObjVal), ecart_mip=float(m.MIPGap) if m.IsMIP else 0.0,
        ouverts=ouverts, affectation=aff, flux=flux, entrepots=tab_ent,
        couts={"fixes": cout_fixe, "manutention": cout_manut,
               "livraison_estimee": cout_liv, "approvisionnement": cout_app},
        demande_entrepot_produit=dem_entrepot_produit,
        volume_hebdo_produit_moyen=(dem_prod.sum() * somme_s / donnees.horizon).to_dict(),
        somme_saison=somme_s, pic_saison=pic_s, capacites_usine_horizon=cap_u,
    )
    return res
