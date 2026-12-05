"""Module D - Tournées de véhicules avec capacités et fenêtres de temps (PLNE).

Pour chaque entrepôt ouvert (module B) on résout un CVRPTW :
Ensembles   : N visites clients (un client dont la demande dépasse un camion est scindé),
              nœuds 0 (départ entrepôt) et N+1 (retour entrepôt)
Paramètres  : dem_i (kL, semaine de référence), Q capacité, d_ij (km, module A), tau_ij (min),
              s_i temps de service, [a_i, b_i] fenêtre de temps, Tmax durée de la journée,
              c coût/km, F coût fixe par tournée, G surcoût de sous-traitance, flotte propre
Variables   : x_ij in {0,1}  l'arc (i,j) est parcouru        ld_i in [dem_i, Q]  charge cumulée
              t_i in [a_i, b_i]  début du service           extra >= 0  camions sous-traités
Objectif    : min  c sum d_ij x_ij + F sum_j x_0j + G extra
Contraintes : (1) sum_j x_ij = 1 et sum_j x_ji = 1 pour tout client i   (visite unique)
              (2) ld_j >= ld_i + dem_j - Q (1 - x_ij)                   (capacité, élimine les sous-tours)
              (3) t_j >= t_i + s_i + tau_ij - M_ij (1 - x_ij)           (temps, élimine les sous-tours)
              (4) t_{N+1} <= Tmax                                        (durée de la journée)
              (5) extra >= sum_j x_0j - flotte
Les arcs impossibles (capacité ou fenêtres de temps) sont supprimés avant la résolution.
Une solution de départ (une tournée par client) garantit toujours une solution réalisable.
"""
import math
import time

import gurobipy as gp
from gurobipy import GRB
import pandas as pd

from .module_a_reseau import chemin, creer_env, distance


def _hhmm(minutes):
    minutes = int(round(minutes)) + 8 * 60
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _construire_visites(clients_site, dem_sem, Q, fenetres):
    visites = []
    for cid, row in clients_site.iterrows():
        dem = float(dem_sem[cid])
        n = max(1, math.ceil(dem / Q - 1e-9))
        for r in range(n):
            visites.append({
                "client": cid, "ville": row["ville"], "dem": dem / n,
                "a": float(row["fenetre_debut_min"]) if fenetres else 0.0,
                "b": float(row["fenetre_fin_min"]) if fenetres else None,
                "s": float(row["service_min"]) if r == 0 else 10.0, "part": r + 1, "nb_parts": n})
    return visites


def resoudre_site(donnees, resA, entrepot, clients_site, dem_sem, params, veh):
    P = donnees.p
    dloc = P.get("distance_locale_km", 4.0)
    tmax = float(P.get("duree_journee_min", 600))
    Q = float(veh["capacite_kl"])
    vit = float(veh["vitesse_kmh"])
    ft = params.facteur_transport
    c_km, c_fix = float(veh["cout_km_tnd"]) * ft, float(veh["cout_fixe_tournee_tnd"]) * ft
    c_sous = float(veh["surcout_sous_traitance_tnd"]) * ft
    flotte = int(entrepot["nb_camions"])
    ville_dep = entrepot["ville"]
    avert = []

    vis = _construire_visites(clients_site, dem_sem, Q, params.fenetres_temps)
    N = len(vis)
    if N == 0:
        return None
    nodes = list(range(N + 2))
    ville = {0: ville_dep, N + 1: ville_dep}
    for k, v in enumerate(vis, start=1):
        ville[k] = v["ville"]

    def dkm(i, j):
        if i == j:
            return 0.0
        a, b = (0 if i == N + 1 else i), (0 if j == N + 1 else j)
        if a != 0 and b != 0 and vis[a - 1]["client"] == vis[b - 1]["client"]:
            return 0.0
        if a == 0 and b == 0:
            return 0.0
        return distance(resA, ville[i], ville[j], dloc)

    tau = {(i, j): dkm(i, j) / vit * 60.0 for i in nodes for j in nodes}
    s = {k: vis[k - 1]["s"] for k in range(1, N + 1)}
    dem = {k: vis[k - 1]["dem"] for k in range(1, N + 1)}

    tmax_eff = max([tmax] + [tau[0, k] + s[k] + tau[k, N + 1] for k in range(1, N + 1)])
    if tmax_eff > tmax + 1e-6:
        avert.append(f"{entrepot['id']} : durée de journée portée à {tmax_eff:.0f} min "
                     "pour atteindre le client le plus éloigné.")
    a, b = {}, {}
    for k in range(1, N + 1):
        a[k] = vis[k - 1]["a"]
        bk = vis[k - 1]["b"] if vis[k - 1]["b"] is not None else tmax_eff
        if bk < tau[0, k] - 1e-6:
            avert.append(f"{entrepot['id']} : fenêtre de {vis[k - 1]['client']} élargie "
                         "(inaccessible à temps depuis l'entrepôt).")
            bk = tau[0, k]
        b[k] = bk
    e = {k: max(a[k], tau[0, k]) for k in range(1, N + 1)}

    arcs = []
    for j in range(1, N + 1):
        arcs.append((0, j))
    for i in range(1, N + 1):
        arcs.append((i, N + 1))
        for j in range(1, N + 1):
            if i == j:
                continue
            if dem[i] + dem[j] > Q + 1e-9:
                continue
            if e[i] + s[i] + tau[i, j] > b[j] + 1e-9:
                continue
            arcs.append((i, j))

    m = gp.Model(f"module_D_{entrepot['id']}", env=creer_env())
    x = m.addVars(arcs, vtype=GRB.BINARY, name="x")
    ld = m.addVars(range(1, N + 1), lb={k: dem[k] for k in range(1, N + 1)}, ub=Q, name="ld")
    t = m.addVars(range(1, N + 1), lb={k: a[k] for k in range(1, N + 1)},
                  ub={k: b[k] for k in range(1, N + 1)}, name="t")
    t_fin = m.addVar(lb=0.0, ub=tmax_eff, name="t_fin")
    extra = m.addVar(lb=0.0, name="extra")
    nveh = gp.quicksum(x[0, j] for j in range(1, N + 1))

    m.setObjective(c_km * gp.quicksum(dkm(i, j) * x[i, j] for i, j in arcs)
                   + c_fix * nveh + c_sous * extra, GRB.MINIMIZE)
    for i in range(1, N + 1):
        m.addConstr(gp.quicksum(x[i, j] for j in range(1, N + 2) if (i, j) in x) == 1,
                    name=f"sortie_{i}")
        m.addConstr(gp.quicksum(x[h, i] for h in range(0, N + 1) if (h, i) in x) == 1,
                    name=f"entree_{i}")
    m.addConstr(extra >= nveh - flotte, name="sous_traitance")
    for i, j in arcs:
        if i == 0:
            m.addConstr(t[j] >= tau[0, j] * x[0, j], name=f"t_dep_{j}")
        elif j == N + 1:
            big = max(0.0, b[i] + s[i] + tau[i, N + 1])
            m.addConstr(t_fin >= t[i] + s[i] + tau[i, N + 1] - big * (1 - x[i, j]),
                        name=f"t_fin_{i}")
        else:
            m.addConstr(ld[j] >= ld[i] + dem[j] - Q * (1 - x[i, j]), name=f"cap_{i}_{j}")
            big = max(0.0, b[i] + s[i] + tau[i, j] - a[j])
            m.addConstr(t[j] >= t[i] + s[i] + tau[i, j] - big * (1 - x[i, j]), name=f"tps_{i}_{j}")

    # solution de départ : une tournée par client
    for (i, j) in arcs:
        x[i, j].Start = 1.0 if (i == 0 or j == N + 1) else 0.0
    for k in range(1, N + 1):
        ld[k].Start = dem[k]
        t[k].Start = max(a[k], tau[0, k])
    m.setParam("TimeLimit", params.temps_limite_tournees)
    m.setParam("MIPGap", params.ecart_mip_tournees)
    m.optimize()

    if m.SolCount == 0:
        return {"statut": "aucune_solution", "avertissements": avert, "nb_visites": N}

    suivant = {i: j for (i, j) in arcs if i != 0 and x[i, j].X > 0.5}
    departs = [j for (i, j) in arcs if i == 0 and x[i, j].X > 0.5]
    tournees, etapes = [], []
    for num, premier in enumerate(sorted(departs), start=1):
        seq, u = [], premier
        while u != N + 1:
            seq.append(u)
            u = suivant[u]
        # horaires au plus tôt
        pos, tps, charge, dist_tot = 0, 0.0, 0.0, 0.0
        villes_route = [ville_dep]
        for ordre, k in enumerate(seq, start=1):
            dist_tot += dkm(pos, k)
            tps = max(tps + tau[pos, k], a[k])
            arrivee = tps
            charge += dem[k]
            tps += s[k]
            etapes.append({
                "entrepot": entrepot["id"], "tournee": f"{entrepot['id']}-T{num}", "ordre": ordre,
                "client": vis[k - 1]["client"], "ville": vis[k - 1]["ville"],
                "arrivee": _hhmm(arrivee), "depart": _hhmm(tps),
                "fenetre": f"{_hhmm(a[k])}-{_hhmm(b[k])}", "livraison_kl": dem[k],
                "charge_cumulee_kl": charge})
            villes_route += chemin(resA, ville[pos], ville[k])[1:] if ville[pos] != ville[k] else []
            pos = k
        dist_tot += dkm(pos, N + 1)
        villes_route += chemin(resA, ville[pos], ville_dep)[1:] if ville[pos] != ville_dep else []
        retour = tps + tau[pos, N + 1]
        tournees.append({
            "entrepot": entrepot["id"], "tournee": f"{entrepot['id']}-T{num}",
            "clients": [vis[k - 1]["client"] for k in seq],
            "nb_clients": len(seq), "charge_kl": sum(dem[k] for k in seq),
            "taux_remplissage": sum(dem[k] for k in seq) / Q,
            "distance_km": dist_tot, "duree_min": retour,
            "retour": _hhmm(retour), "cout_tnd": c_km * dist_tot + c_fix,
            "chemin_villes": villes_route})
    nb = len(tournees)
    return {"statut": "optimal" if m.Status == GRB.OPTIMAL else "limite_temps",
            "ecart_mip": float(m.MIPGap), "tournees": tournees, "etapes": etapes,
            "nb_visites": N, "nb_camions": nb, "flotte": flotte,
            "sous_traitance": max(0, nb - flotte),
            "cout_tnd": float(c_km * sum(t_["distance_km"] for t_ in tournees) + c_fix * nb
                              + c_sous * max(0, nb - flotte)),
            "distance_km": float(sum(t_["distance_km"] for t_ in tournees)),
            "temps_s": m.Runtime, "avertissements": avert}


def resoudre_tournees(donnees, resA, resB, params, log=None):
    t0 = time.time()
    veh = donnees.vehicules.iloc[0]
    saison = donnees.saisonnalite["facteur"]
    fact = float(saison.max()) if params.semaine_reference == "pointe" else float(saison.mean())
    aff = resB["affectation"]
    dem_sem = (donnees.demande_par_client() * params.facteur_demande * fact).to_dict()
    clients = donnees.clients.set_index("id")
    entrepots = donnees.entrepots.set_index("id")

    sites, tournees, etapes, avert = {}, [], [], []
    for j in resB["ouverts"]:
        ids = list(aff.loc[aff["entrepot"] == j, "client"])
        if not ids:
            continue
        ent = dict(entrepots.loc[j])
        ent["id"] = j
        r = resoudre_site(donnees, resA, ent, clients.loc[ids], dem_sem, params, veh)
        if r is None:
            continue
        sites[j] = r
        avert += r.get("avertissements", [])
        if r["statut"] == "aucune_solution":
            continue
        tournees += r["tournees"]
        etapes += r["etapes"]

    tab_t = pd.DataFrame(tournees)
    tab_e = pd.DataFrame(etapes)
    resume = pd.DataFrame([{
        "entrepot": j, "nom": entrepots.at[j, "nom"], "nb_clients": r.get("nb_visites"),
        "nb_tournees": r.get("nb_camions"), "flotte": r.get("flotte"),
        "sous_traitance": r.get("sous_traitance"), "distance_km": r.get("distance_km"),
        "cout_hebdo_tnd": r.get("cout_tnd"), "statut": r["statut"],
        "ecart_mip": r.get("ecart_mip")} for j, r in sites.items()])
    ok = all(r["statut"] in ("optimal", "limite_temps") for r in sites.values())
    return {
        "statut": "optimal" if ok and all(r["statut"] == "optimal" for r in sites.values())
        else ("limite_temps" if ok else "erreur"),
        "message": "" if ok else "Un entrepôt n'a pas de solution de tournées.",
        "tournees": tab_t, "etapes": tab_e, "resume": resume, "sites": sites,
        "facteur_semaine": fact, "semaine_reference": params.semaine_reference,
        "cout_hebdo_tnd": float(sum(r.get("cout_tnd", 0) for r in sites.values())),
        "distance_hebdo_km": float(sum(r.get("distance_km", 0) for r in sites.values())),
        "nb_tournees": int(sum(r.get("nb_camions", 0) for r in sites.values())),
        "avertissements": avert, "temps_s": time.time() - t0,
    }
