"""Module A - Réseau routier : plus courts chemins entre toutes les villes (PLNE).

Pour chaque couple (s, t) on résout :
    min  sum_{(i,j)} d_ij * x_ij
    s.c. sum_j x_sj - sum_j x_js = 1          (origine)
         sum_j x_tj - sum_j x_jt = -1         (destination)
         sum_j x_ij - sum_j x_ji = 0          (autres nœuds)
         x_ij in {0,1}
Le modèle est construit une seule fois ; seul le second membre change d'un couple à l'autre.
Sorties : matrice des distances (-> modules B, D) et chemins (-> cartes).
"""
import itertools
import time

import gurobipy as gp
import pandas as pd
from gurobipy import GRB

INF = float("inf")


def creer_env():
    env = gp.Env(empty=True)
    env.setParam("OutputFlag", 0)
    env.start()
    return env


def calculer_reseau(donnees, params=None, log=None):
    t0 = time.time()
    ids = list(donnees.villes["id"])
    fermees = set()
    if params is not None:
        fermees = {frozenset(r) for r in params.routes_fermees}

    arcs, dist_arc = [], {}
    for r in donnees.routes.itertuples():
        if frozenset((r.origine, r.destination)) in fermees:
            continue
        for a, b in ((r.origine, r.destination), (r.destination, r.origine)):
            if (a, b) not in dist_arc or r.distance_km < dist_arc[(a, b)]:
                dist_arc[(a, b)] = float(r.distance_km)
    arcs = list(dist_arc)

    env = creer_env()
    m = gp.Model("module_A_plus_courts_chemins", env=env)
    x = m.addVars(arcs, vtype=GRB.BINARY, name="x")
    m.setObjective(gp.quicksum(dist_arc[a] * x[a] for a in arcs), GRB.MINIMIZE)
    bal = {}
    for n in ids:
        sortants = [a for a in arcs if a[0] == n]
        entrants = [a for a in arcs if a[1] == n]
        bal[n] = m.addConstr(
            gp.quicksum(x[a] for a in sortants) - gp.quicksum(x[a] for a in entrants) == 0,
            name=f"flot_{n}")

    dist = pd.DataFrame(0.0, index=ids, columns=ids)
    chemins = {}
    non_connectes = []
    for s, t in itertools.combinations(ids, 2):
        bal[s].RHS = 1
        bal[t].RHS = -1
        m.optimize()
        if m.Status == GRB.OPTIMAL:
            suivant = {a[0]: a[1] for a in arcs if x[a].X > 0.5}
            chemin, u = [s], s
            while u != t:
                u = suivant[u]
                chemin.append(u)
            dist.loc[s, t] = dist.loc[t, s] = m.ObjVal
            chemins[(s, t)] = chemin
        else:
            dist.loc[s, t] = dist.loc[t, s] = INF
            non_connectes.append((s, t))
        bal[s].RHS = 0
        bal[t].RHS = 0

    # distance directe minimale vs plus court chemin (indicateur d'intérêt du module)
    directes = {}
    for (a, b), d in dist_arc.items():
        directes[(a, b)] = d
    gain = [directes[(s, t)] - dist.loc[s, t] for (s, t) in directes
            if s < t and directes[(s, t)] > dist.loc[s, t] + 1e-9]
    return {
        "statut": "optimal" if not non_connectes else "partiel",
        "message": "" if not non_connectes else
        f"{len(non_connectes)} couple(s) de villes non connectés",
        "dist": dist,
        "chemins": chemins,
        "non_connectes": non_connectes,
        "nb_arcs": len(arcs),
        "nb_resolutions": len(ids) * (len(ids) - 1) // 2,
        "nb_routes_directes_ameliorees": len(gain),
        "temps_s": time.time() - t0,
    }


def chemin(resA, s, t):
    """Liste ordonnée des villes du plus court chemin de s à t."""
    if s == t:
        return [s]
    if (s, t) in resA["chemins"]:
        return list(resA["chemins"][(s, t)])
    if (t, s) in resA["chemins"]:
        return list(reversed(resA["chemins"][(t, s)]))
    return []


def distance(resA, s, t, distance_locale=4.0):
    """Distance entre deux villes (distance locale si identiques)."""
    if s == t:
        return float(distance_locale)
    return float(resA["dist"].loc[s, t])
