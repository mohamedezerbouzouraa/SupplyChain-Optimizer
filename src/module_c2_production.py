"""Module C2 - Planification de la production multi-produits avec coûts de lancement (PLM).

Ensembles   : P usines, K produits, T semaines
Paramètres  : d_pkt demande (kL, venant de B), v_k coût matières par kL (venant de C1),
              g_p conditionnement, h_p stockage, S_p capacité de stockage,
              H_p heures normales, O_p heures sup. max, co_p coût de l'heure sup., r_p débit (kL/h),
              A_k coût de lancement, tau_k temps de lancement (h), pi pénalité de vente perdue
Variables   : q_pkt >= 0   production (kL)           s_pkt >= 0  stock de fin de semaine (kL)
              l_pkt >= 0   demande non satisfaite     o_pt >= 0   heures supplémentaires
              u_pkt in {0,1}  lancement de la production du produit k à la semaine t
              w_pk >= 0    manque de stock de sécurité final
Objectif    : min sum (v_k + g_p) q + sum A_k u + sum h_p s + sum co_p o + pi sum l + pi_s sum w
Contraintes : (1) s_pk,t-1 + q_pkt - s_pkt = d_pkt - l_pkt          bilan de stock
              (2) q_pkt <= M_pk u_pkt                                 lien production / lancement
              (3) sum_k q_pkt / r_p + sum_k tau_k u_pkt <= H_p + o_pt capacité horaire
              (4) o_pt <= O_p ;  sum_k s_pkt <= S_p ;  l_pkt <= d_pkt
              (5) s_pk,T + w_pk >= SS_pk                              stock de sécurité final
"""
import time

import gurobipy as gp
import numpy as np
import pandas as pd
from gurobipy import GRB

from .module_a_reseau import creer_env


def demande_par_usine(donnees, resB, params):
    """Répartit la demande des entrepôts entre les usines (selon les flux de B).

    Retourne un dict (usine, produit) -> np.array des demandes hebdomadaires (kL).
    """
    saison = donnees.saisonnalite["facteur"].to_numpy(dtype=float)
    usines = list(donnees.usines["id"])
    produits = list(donnees.produits["id"])
    dep = resB["demande_entrepot_produit"]            # entrepôt x produit, kL/sem de base
    flux = resB["flux"]
    d = {(p, k): np.zeros(len(saison)) for p in usines for k in produits}
    for j in dep.index:
        sous = flux[flux["entrepot"] == j]
        total = sous["volume_horizon_kl"].sum()
        if total <= 1e-9:
            continue
        for row in sous.itertuples():
            part = row.volume_horizon_kl / total
            for k in produits:
                d[(row.usine, k)] += part * float(dep.at[j, k]) * saison
    return d


def resoudre_production(donnees, demande, cout_matiere, params, log=None):
    """demande : dict (usine, produit) -> array(T) ; cout_matiere : dict produit -> TND/kL."""
    t0 = time.time()
    Pm = donnees.p
    U = list(donnees.usines["id"])
    K = list(donnees.produits["id"])
    T = list(range(donnees.horizon))
    us = donnees.usines.set_index("id")
    pr = donnees.produits.set_index("id")
    pen = Pm.get("penalite_vente_perdue_tnd_kl", 1500.0)
    pen_ss = Pm.get("penalite_stock_securite_tnd_kl", 400.0)
    s0f = Pm.get("stock_initial_semaines", 0.3)
    ssf = Pm.get("stock_securite_semaines", 0.25)

    d = {(p, k, t): float(demande[(p, k)][t]) for p in U for k in K for t in T}
    moy = {(p, k): float(np.mean(demande[(p, k)])) for p in U for k in K}
    s0 = {(p, k): s0f * moy[(p, k)] for p in U for k in K}
    ss = {(p, k): ssf * moy[(p, k)] for p in U for k in K}
    heures = {p: float(us.at[p, "heures_semaine"]) * params.facteur_capacite_usine for p in U}

    m = gp.Model("module_C2_production", env=creer_env())
    q = m.addVars(U, K, T, lb=0.0, name="q")
    s = m.addVars(U, K, T, lb=0.0, name="s")
    l = m.addVars(U, K, T, lb=0.0, name="l")
    u = m.addVars(U, K, T, vtype=GRB.BINARY, name="u")
    o = m.addVars(U, T, lb=0.0, name="o")
    w = m.addVars(U, K, lb=0.0, name="w")

    obj = gp.LinExpr()
    for p in U:
        for k in K:
            for t in T:
                obj += (cout_matiere[k] + us.at[p, "cout_conditionnement_tnd_kl"]) * q[p, k, t]
                obj += pr.at[k, "cout_lancement_tnd"] * u[p, k, t]
                obj += us.at[p, "cout_stockage_tnd_kl_semaine"] * s[p, k, t]
                obj += pen * l[p, k, t]
            obj += pen_ss * w[p, k]
        for t in T:
            obj += us.at[p, "cout_heure_sup_tnd"] * o[p, t]
    m.setObjective(obj, GRB.MINIMIZE)

    for p in U:
        debit = float(us.at[p, "debit_kl_h"])
        hmax = heures[p] + float(us.at[p, "heures_sup_max"])
        for k in K:
            tau = float(pr.at[k, "temps_lancement_h"])
            big_m = max((hmax - tau) * debit, 0.0)
            for t in T:
                prev = s0[(p, k)] if t == 0 else s[p, k, t - 1]
                m.addConstr(prev + q[p, k, t] - s[p, k, t] == d[p, k, t] - l[p, k, t],
                            name=f"bilan_{p}_{k}_{t}")
                m.addConstr(q[p, k, t] <= big_m * u[p, k, t], name=f"lancement_{p}_{k}_{t}")
                m.addConstr(l[p, k, t] <= d[p, k, t], name=f"perte_max_{p}_{k}_{t}")
            m.addConstr(s[p, k, T[-1]] + w[p, k] >= ss[(p, k)], name=f"secu_{p}_{k}")
        for t in T:
            m.addConstr(
                gp.quicksum(q[p, k, t] / debit + float(pr.at[k, "temps_lancement_h"]) * u[p, k, t]
                            for k in K) <= heures[p] + o[p, t], name=f"heures_{p}_{t}")
            m.addConstr(o[p, t] <= float(us.at[p, "heures_sup_max"]), name=f"hsup_{p}_{t}")
            m.addConstr(gp.quicksum(s[p, k, t] for k in K)
                        <= float(us.at[p, "capacite_stockage_kl"]), name=f"stockage_{p}_{t}")
    m.setParam("MIPGap", 0.005)
    m.setParam("TimeLimit", 60)
    m.optimize()

    res = {"temps_s": time.time() - t0, "nb_variables": m.NumVars,
           "nb_contraintes": m.NumConstrs}
    if m.SolCount == 0:
        res.update(statut="infaisable", message="Aucun plan de production réalisable.")
        return res

    lignes = []
    for p in U:
        for k in K:
            for t in T:
                lignes.append({
                    "usine": p, "produit": k, "semaine": t + 1,
                    "demande_kl": d[p, k, t], "production_kl": q[p, k, t].X,
                    "stock_fin_kl": s[p, k, t].X, "lancement": int(round(u[p, k, t].X)),
                    "non_satisfait_kl": l[p, k, t].X})
    plan = pd.DataFrame(lignes)

    cap = []
    for p in U:
        debit = float(us.at[p, "debit_kl_h"])
        for t in T:
            h_prod = sum(q[p, k, t].X / debit for k in K)
            h_lanc = sum(float(pr.at[k, "temps_lancement_h"]) * round(u[p, k, t].X) for k in K)
            cap.append({"usine": p, "semaine": t + 1, "heures_production": h_prod,
                        "heures_lancement": h_lanc, "heures_sup": o[p, t].X,
                        "heures_normales": heures[p],
                        "utilisation": (h_prod + h_lanc) / (heures[p] + float(us.at[p, "heures_sup_max"]))})
    capacite = pd.DataFrame(cap)

    c_mat = sum(cout_matiere[k] * q[p, k, t].X for p in U for k in K for t in T)
    c_cond = sum(us.at[p, "cout_conditionnement_tnd_kl"] * q[p, k, t].X for p in U for k in K for t in T)
    c_lanc = sum(pr.at[k, "cout_lancement_tnd"] * round(u[p, k, t].X) for p in U for k in K for t in T)
    c_stock = sum(us.at[p, "cout_stockage_tnd_kl_semaine"] * s[p, k, t].X for p in U for k in K for t in T)
    c_hs = sum(us.at[p, "cout_heure_sup_tnd"] * o[p, t].X for p in U for t in T)
    c_perdu = pen * sum(l[p, k, t].X for p in U for k in K for t in T)
    c_ss = pen_ss * sum(w[p, k].X for p in U for k in K)
    dem_tot = float(sum(d.values()))
    perdu = float(sum(l[p, k, t].X for p in U for k in K for t in T))

    res.update(
        statut="optimal" if m.Status == GRB.OPTIMAL else "limite_temps", message="",
        objectif=float(m.ObjVal), ecart_mip=float(m.MIPGap), plan=plan, capacite=capacite,
        couts={"matieres": float(c_mat), "conditionnement": float(c_cond),
               "lancements": float(c_lanc), "stockage": float(c_stock),
               "heures_sup": float(c_hs), "ventes_perdues": float(c_perdu),
               "stock_securite_manquant": float(c_ss)},
        demande_totale_kl=dem_tot, production_totale_kl=float(plan["production_kl"].sum()),
        non_satisfait_kl=perdu, taux_service=1.0 - perdu / dem_tot if dem_tot else 1.0,
        nb_lancements=int(plan["lancement"].sum()),
    )
    return res
