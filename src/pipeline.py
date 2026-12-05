"""Chaînage des modules A -> B -> C1 -> C2 -> D, indicateurs (KPI) et export."""
import io
import json
import time

import pandas as pd

from .module_a_reseau import calculer_reseau
from .module_b_localisation import resoudre_localisation
from .module_c1_melange import resoudre_melange
from .module_c2_production import demande_par_usine, resoudre_production
from .module_d_tournees import resoudre_tournees

ORDRE = ["A", "B", "C1", "C2", "D"]
NOMS = {"A": "A · Réseau routier", "B": "B · Localisation", "C1": "C1 · Mélange",
        "C2": "C2 · Production", "D": "D · Tournées"}


def executer(donnees, params, resA=None, progression=None):
    """Exécute toute la chaîne. Retourne un dictionnaire de résultats.

    `resA` : résultat du module A à réutiliser si le réseau n'a pas changé.
    `progression` : fonction (module, fraction) appelée avant chaque étape.
    """
    def etape(nom, frac):
        if progression:
            progression(nom, frac)

    t0 = time.time()
    res = {"params": params, "statut": "ok", "erreur": None, "modules": {}}

    etape("A", 0.05)
    if resA is None:
        resA = calculer_reseau(donnees, params)
    res["A"] = resA

    etape("B", 0.25)
    resB = resoudre_localisation(donnees, resA, params)
    res["B"] = resB
    if resB["statut"] not in ("optimal", "limite_temps"):
        res.update(statut="echec", erreur=("B", resB.get("message", "Échec du module B")))
        res["temps_s"] = time.time() - t0
        return res

    etape("C1", 0.45)
    resC1 = resoudre_melange(donnees, resB["volume_hebdo_produit_moyen"], params)
    res["C1"] = resC1
    if resC1["statut"] != "optimal":
        res.update(statut="echec", erreur=("C1", resC1.get("message", "Échec du module C1")))
        res["temps_s"] = time.time() - t0
        return res

    etape("C2", 0.60)
    dem = demande_par_usine(donnees, resB, params)
    resC2 = resoudre_production(donnees, dem, resC1["cout_par_kl"], params)
    res["C2"] = resC2
    if resC2["statut"] not in ("optimal", "limite_temps"):
        res.update(statut="echec", erreur=("C2", resC2.get("message", "Échec du module C2")))
        res["temps_s"] = time.time() - t0
        return res

    etape("D", 0.75)
    resD = resoudre_tournees(donnees, resA, resB, params)
    res["D"] = resD
    if resD["statut"] == "erreur":
        res.update(statut="echec", erreur=("D", resD.get("message", "Échec du module D")))
        res["temps_s"] = time.time() - t0
        return res

    etape("fin", 1.0)
    res["temps_s"] = time.time() - t0
    res["kpi"] = calculer_kpi(donnees, res)
    return res


def calculer_kpi(donnees, res):
    """Indicateurs consolidés, sur l'horizon complet (12 semaines par défaut)."""
    B, C2, D = res["B"], res["C2"], res["D"]
    P = donnees.p
    H = donnees.horizon
    saison = donnees.saisonnalite["facteur"]
    params = res["params"]
    veh = donnees.vehicules.iloc[0]

    # tournées : la semaine de référence est extrapolée à l'horizon par le facteur saisonnier
    fact_ref = D["facteur_semaine"]
    fact_horizon = float(saison.sum()) / fact_ref if fact_ref else float(H)
    cout_tournees = D["cout_hebdo_tnd"] * fact_horizon
    dist_tournees = D["distance_hebdo_km"] * fact_horizon

    c_fixes = B["couts"]["fixes"]
    c_manut = B["couts"]["manutention"]
    c_appro = B["couts"]["approvisionnement"]
    c_prod = sum(C2["couts"].values())
    total = c_fixes + c_manut + c_appro + c_prod + cout_tournees

    prix = donnees.produits.set_index("id")["prix_vente_tnd_kl"]
    dem_prod = C2["plan"].groupby("produit")["demande_kl"].sum()
    vendu = dem_prod - C2["plan"].groupby("produit")["non_satisfait_kl"].sum()
    revenu = float((vendu * prix.reindex(vendu.index)).sum())
    volume = float(dem_prod.sum())

    co2 = dist_tournees * P.get("co2_kg_par_km", 0.85) / 1000.0
    ent = B["entrepots"]
    ouverts = ent[ent["ouvert"]]
    util_ent = float(ouverts["utilisation"].mean()) if len(ouverts) else 0.0
    t = D["tournees"]
    remplissage = float(t["taux_remplissage"].mean()) if len(t) else 0.0

    return {
        "cout_total": total,
        "cout_par_poste": {
            "Ouverture des entrepôts": c_fixes,
            "Manutention": c_manut,
            "Approvisionnement usines → entrepôts": c_appro,
            "Matières premières": C2["couts"]["matieres"],
            "Conditionnement": C2["couts"]["conditionnement"],
            "Lancements de production": C2["couts"]["lancements"],
            "Stockage usines": C2["couts"]["stockage"],
            "Heures supplémentaires": C2["couts"]["heures_sup"],
            "Livraisons (tournées)": cout_tournees,
            "Ventes perdues et stock de sécurité": C2["couts"]["ventes_perdues"]
            + C2["couts"]["stock_securite_manquant"],
        },
        "revenu": revenu, "marge": revenu - total,
        "marge_pct": (revenu - total) / revenu if revenu else 0.0,
        "volume_kl": volume, "cout_par_kl": total / volume if volume else 0.0,
        "taux_service": C2["taux_service"],
        "nb_entrepots": len(B["ouverts"]), "entrepots_ouverts": B["ouverts"],
        "utilisation_entrepots": util_ent,
        "nb_tournees_semaine": D["nb_tournees"],
        "taux_remplissage": remplissage,
        "distance_tournees_km": dist_tournees,
        "sous_traitance": int(D["resume"]["sous_traitance"].sum()) if len(D["resume"]) else 0,
        "nb_lancements": C2["nb_lancements"],
        "heures_sup": float(C2["capacite"]["heures_sup"].sum()),
        "co2_tonnes": co2,
        "distance_clients_moy": float(B["affectation"]["distance_km"].mean()),
        "temps_s": res["temps_s"],
    }


# --------------------------------------------------------------------------- tables d'export
def tables_resultats(donnees, res):
    """Dictionnaire nom -> DataFrame, prêt pour CSV / Excel."""
    out = {}
    k = res["kpi"]
    out["kpi"] = pd.DataFrame([
        ("Coût total (TND)", k["cout_total"]), ("Revenu (TND)", k["revenu"]),
        ("Marge (TND)", k["marge"]), ("Marge (%)", k["marge_pct"] * 100),
        ("Volume (kL)", k["volume_kl"]), ("Coût par kL (TND)", k["cout_par_kl"]),
        ("Taux de service (%)", k["taux_service"] * 100),
        ("Entrepôts ouverts", k["nb_entrepots"]),
        ("Utilisation moyenne des entrepôts (%)", k["utilisation_entrepots"] * 100),
        ("Tournées par semaine de référence", k["nb_tournees_semaine"]),
        ("Remplissage moyen des camions (%)", k["taux_remplissage"] * 100),
        ("Distance de livraison sur l'horizon (km)", k["distance_tournees_km"]),
        ("Lancements de production", k["nb_lancements"]),
        ("Heures supplémentaires", k["heures_sup"]),
        ("Émissions CO2 des livraisons (t)", k["co2_tonnes"]),
    ], columns=["indicateur", "valeur"])
    out["couts"] = pd.DataFrame(list(k["cout_par_poste"].items()), columns=["poste", "tnd"])
    out["entrepots"] = res["B"]["entrepots"]
    out["affectation_clients"] = res["B"]["affectation"]
    out["flux_usine_entrepot"] = res["B"]["flux"]
    out["recettes_kg_par_tonne"] = res["C1"]["recettes"].reset_index().rename(
        columns={"index": "produit"})
    out["qualite"] = res["C1"]["qualite"]
    out["matieres"] = res["C1"]["consommation"]
    out["plan_production"] = res["C2"]["plan"]
    out["capacite_usines"] = res["C2"]["capacite"]
    t = res["D"]["tournees"].copy()
    if len(t):
        t["clients"] = t["clients"].apply(lambda v: " > ".join(v))
        t = t.drop(columns=["chemin_villes"])
    out["tournees"] = t
    out["etapes_tournees"] = res["D"]["etapes"]
    return out


def exporter_excel(donnees, res):
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        for nom, df in tables_resultats(donnees, res).items():
            df.to_excel(w, sheet_name=nom[:31], index=False)
    return buf.getvalue()


def exporter_json(donnees, res):
    contenu = {"parametres": res["params"].to_dict(), "kpi": res["kpi"]}
    contenu["tables"] = {nom: json.loads(df.to_json(orient="records", force_ascii=False))
                         for nom, df in tables_resultats(donnees, res).items()}
    return json.dumps(contenu, ensure_ascii=False, indent=2, default=float).encode("utf-8")


def exporter_csv_zip(donnees, res):
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nom, df in tables_resultats(donnees, res).items():
            z.writestr(f"{nom}.csv", df.to_csv(index=False, encoding="utf-8-sig"))
    return buf.getvalue()
