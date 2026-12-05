"""Module C1 - Mélange des matières premières : recettes de coût minimal (PL continue).

Ensembles   : K produits, R matières premières, A attributs qualité (sucre, acide, jus, CO2, arôme)
Paramètres  : pr_r prix (TND/kg), St_r stock contractuel hebdomadaire (kg), a_ra teneur de r en a,
              [lo_kr, hi_kr] bornes de la recette (kg par tonne de produit),
              [mn_ka, mx_ka] exigences qualité, W_k volume hebdomadaire moyen (kL ~ tonnes, venant de B),
              theta surcoût d'achat spot
Variables   : x_kr >= 0   kg de la matière r par tonne de produit k
              e_r  >= 0   kg achetés au comptant (au-delà du stock contractuel)
Objectif    : min sum_k W_k sum_r pr_r x_kr + sum_r theta pr_r e_r
Contraintes : (1) sum_r x_kr = 1000                              bilan matière (1 t de produit)
              (2) mn_ka <= (1/1000) sum_r a_ra x_kr <= mx_ka     qualité
              (3) lo_kr <= x_kr <= hi_kr                         recette autorisée (sinon x_kr = 0)
              (4) sum_k W_k x_kr <= St_r + e_r                   stock hebdomadaire partagé
Les prix duaux de (4) donnent la valeur marginale d'un kg de stock supplémentaire.
Sortie : coût de la matière par kL de produit (-> C2).
"""
import time

import gurobipy as gp
import pandas as pd
from gurobipy import GRB

from .module_a_reseau import creer_env

ATTRIBUTS = ["sucre", "acide", "jus", "co2", "arome"]
UNITES = {"sucre": "g/kg", "acide": "g/kg", "jus": "fraction", "co2": "g/kg", "arome": "g/kg"}


def resoudre_melange(donnees, volumes_produit, params, log=None):
    """volumes_produit : dict produit -> volume hebdomadaire moyen (kL) ; venant du module B."""
    t0 = time.time()
    P = donnees.p
    theta = P.get("surcout_achat_spot", 0.35)
    K = list(donnees.produits["id"])
    mat = donnees.matieres.set_index("id")
    R = list(mat.index)
    rec = donnees.recettes.set_index(["produit", "matiere"])
    autorise = [(k, r) for k, r in rec.index if k in K and r in R]
    spec = donnees.specifications

    prix = {}
    for r in R:
        mult = params.facteur_prix_matieres * params.prix_matieres_specifiques.get(r, 1.0)
        prix[r] = float(mat.at[r, "prix_tnd_kg"]) * mult
    W = {k: float(volumes_produit.get(k, 0.0)) for k in K}

    m = gp.Model("module_C1_melange", env=creer_env())
    x = m.addVars(autorise, lb=0.0, name="x")
    e = m.addVars(R, lb=0.0, name="e")
    m.setObjective(
        gp.quicksum(W[k] * prix[r] * x[k, r] for k, r in autorise)
        + gp.quicksum(theta * prix[r] * e[r] for r in R), GRB.MINIMIZE)

    for k in K:
        m.addConstr(gp.quicksum(x[kk, r] for kk, r in autorise if kk == k) == 1000.0,
                    name=f"bilan_{k}")
    for k, r in autorise:
        lo, hi = float(rec.at[(k, r), "min_kg_t"]), float(rec.at[(k, r), "max_kg_t"])
        x[k, r].LB, x[k, r].UB = lo, hi
    qual = {}
    for s in spec.itertuples():
        if s.produit not in K:
            continue
        expr = gp.quicksum(float(mat.at[r, s.attribut]) * x[k, r] / 1000.0
                           for k, r in autorise if k == s.produit)
        if pd.notna(s.min):
            qual[(s.produit, s.attribut, "min")] = m.addConstr(
                expr >= float(s.min), name=f"qual_min_{s.produit}_{s.attribut}")
        if pd.notna(s.max):
            qual[(s.produit, s.attribut, "max")] = m.addConstr(
                expr <= float(s.max), name=f"qual_max_{s.produit}_{s.attribut}")
    stock = {}
    for r in R:
        stock[r] = m.addConstr(
            gp.quicksum(W[kk] * x[kk, rr] for kk, rr in autorise if rr == r and kk in W)
            <= float(mat.at[r, "stock_kg_semaine"]) + e[r], name=f"stock_{r}")
    m.optimize()

    res = {"temps_s": time.time() - t0}
    if m.Status != GRB.OPTIMAL:
        res.update(statut="infaisable",
                   message="Aucune recette ne respecte simultanément les exigences qualité "
                           "et les bornes d'utilisation des matières.")
        return res

    recettes = pd.DataFrame(0.0, index=K, columns=R)
    for k, r in autorise:
        recettes.loc[k, r] = x[k, r].X
    conso = {r: sum(W[k] * recettes.loc[k, r] for k in K) for r in R}
    spot = {r: e[r].X for r in R}

    cout_kl = {}
    for k in K:
        direct = sum(prix[r] * recettes.loc[k, r] for r in R)
        # surcoût spot réparti au prorata de la consommation de chaque produit
        extra = 0.0
        for r in R:
            if conso[r] > 1e-9 and W[k] > 1e-9:
                extra += theta * prix[r] * spot[r] * (W[k] * recettes.loc[k, r] / conso[r]) / W[k]
        cout_kl[k] = direct + extra

    lignes = []
    for s in spec.itertuples():
        if s.produit not in K:
            continue
        val = sum(float(mat.at[r, s.attribut]) * recettes.loc[s.produit, r] for r in R) / 1000.0
        lignes.append({"produit": s.produit, "attribut": s.attribut, "unite": UNITES[s.attribut],
                       "valeur": val, "min": s.min, "max": s.max})
    qualite = pd.DataFrame(lignes)

    lignes = []
    for r in R:
        dual = stock[r].Pi if abs(float(mat.at[r, "stock_kg_semaine"])) < 1e7 else 0.0
        lignes.append({"matiere": r, "nom": mat.at[r, "nom"], "prix_tnd_kg": prix[r],
                       "consommation_kg_sem": conso[r],
                       "stock_kg_sem": float(mat.at[r, "stock_kg_semaine"]),
                       "achat_spot_kg_sem": spot[r],
                       "valeur_marginale_tnd_kg": -dual if dual else 0.0})
    consommation = pd.DataFrame(lignes)

    res.update(statut="optimal", message="", objectif=float(m.ObjVal), recettes=recettes,
               cout_par_kl=cout_kl, qualite=qualite, consommation=consommation,
               volumes=W, nb_variables=m.NumVars, nb_contraintes=m.NumConstrs,
               cout_hebdo=float(m.ObjVal))
    return res
