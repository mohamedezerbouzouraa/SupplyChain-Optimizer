"""Scénarios prédéfinis, exécution en lot et comparaison."""
import pandas as pd

from .parametres import Parametres
from .pipeline import executer


def scenarios_predefinis():
    base = Parametres(nom="Base", description="Situation de référence")
    return [
        base,
        base.modifie(nom="Transport +30 %", facteur_transport=1.3,
                     description="Hausse de 30 % de tous les coûts de transport (carburant, chauffeurs)"),
        base.modifie(nom="Panne entrepôt Tunis", entrepots_fermes=["E1"],
                     description="L'entrepôt de Tunis est indisponible : le réseau doit se réorganiser"),
        base.modifie(nom="Demande +20 % (été)", facteur_demande=1.2,
                     description="Forte saison : +20 % de demande chez tous les clients"),
        base.modifie(nom="Sucre +40 %", prix_matieres_specifiques={"M4": 1.4, "M5": 1.4},
                     description="Le sucre et le sirop de glucose augmentent de 40 %"),
        base.modifie(nom="Budget serré", budget_entrepots=32000.0,
                     description="Budget d'ouverture des entrepôts ramené de 60 000 à 32 000 TND "
                                 "(à 31 000 TND, aucun réseau n'est réalisable)"),
        base.modifie(nom="Route Tunis–Zaghouan coupée", routes_fermees=[["V01", "V07"]],
                     description="Une route principale est coupée : les trajets sont rallongés"),
        base.modifie(nom="Usines -15 % de capacité", facteur_capacite_usine=0.85,
                     description="Heures de production réduites de 15 % (maintenance, pannes)"),
    ]


def resumer(res):
    """Ligne de comparaison pour un résultat (ou un échec)."""
    p = res["params"]
    if res["statut"] != "ok":
        mod, msg = res["erreur"]
        return {"Scénario": p.nom, "Statut": f"Échec ({mod})", "Détail": msg}
    k = res["kpi"]
    return {
        "Scénario": p.nom, "Statut": "Optimal",
        "Coût total (TND)": k["cout_total"], "Marge (TND)": k["marge"],
        "Coût / kL (TND)": k["cout_par_kl"], "Taux de service (%)": k["taux_service"] * 100,
        "Entrepôts ouverts": ", ".join(k["entrepots_ouverts"]), "Nb entrepôts": k["nb_entrepots"],
        "Utilisation entrepôts (%)": k["utilisation_entrepots"] * 100,
        "Tournées / sem.": k["nb_tournees_semaine"],
        "Distance livraison (km)": k["distance_tournees_km"],
        "Remplissage camions (%)": k["taux_remplissage"] * 100,
        "Heures sup.": k["heures_sup"], "Lancements": k["nb_lancements"],
        "CO2 (t)": k["co2_tonnes"],
        "Temps de calcul (s)": k["temps_s"],
    }


def executer_scenarios(donnees, liste, progression=None):
    """Exécute plusieurs scénarios ; le module A est recalculé seulement si le réseau change."""
    resultats = {}
    cache = {}
    for n, p in enumerate(liste):
        if progression:
            progression(p.nom, n / max(1, len(liste)))
        cle = tuple(sorted(tuple(sorted(r)) for r in p.routes_fermees))
        r = executer(donnees, p, resA=cache.get(cle))
        cache.setdefault(cle, r["A"])
        resultats[p.nom] = r
    return resultats


def tableau_comparaison(resultats):
    lignes = [resumer(r) for r in resultats.values()]
    df = pd.DataFrame(lignes)
    return df


def ecarts_vs_base(df, base="Base"):
    """Ajoute les écarts en % par rapport au scénario de base pour les colonnes clés."""
    if base not in set(df["Scénario"]):
        return df
    ref = df[df["Scénario"] == base].iloc[0]
    out = df.copy()
    for col in ["Coût total (TND)", "Marge (TND)", "Coût / kL (TND)", "Distance livraison (km)"]:
        if col in out and pd.notna(ref.get(col)) and ref[col]:
            out[f"Δ {col.split(' (')[0]} (%)"] = (out[col] / ref[col] - 1) * 100
    return out
