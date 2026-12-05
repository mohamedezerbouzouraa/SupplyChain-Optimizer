"""Exécution sans interface : scénario de base + scénarios prédéfinis, résultats dans exports/.

Lancer :  python run_demo.py
"""
import os
import time

import pandas as pd

from src import data_loader as dl
from src import scenarios as sc
from src.pipeline import exporter_excel

RACINE = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(RACINE, "exports")


def main():
    os.makedirs(SORTIE, exist_ok=True)
    donnees = dl.charger_dossier(os.path.join(RACINE, "data"))
    problemes = dl.valider(donnees)
    for niveau, msg in problemes:
        print(f"[{niveau}] {msg}")
    if any(n == "erreur" for n, _ in problemes):
        raise SystemExit("Données invalides : corrigez les erreurs ci-dessus.")

    t0 = time.time()
    liste = sc.scenarios_predefinis()
    res = sc.executer_scenarios(donnees, liste, lambda n, f: print(f"  scénario : {n}"))
    df = sc.tableau_comparaison(res)
    df = sc.ecarts_vs_base(df)
    df.to_csv(os.path.join(SORTIE, "comparaison_scenarios.csv"), index=False, encoding="utf-8-sig")
    base = res["Base"]
    with open(os.path.join(SORTIE, "resultats_base.xlsx"), "wb") as f:
        f.write(exporter_excel(donnees, base))

    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 30)
    cols = [c for c in ["Scénario", "Statut", "Coût total (TND)", "Δ Coût total (%)", "Entrepôts ouverts",
                        "Tournées / sem.", "Distance livraison (km)", "Heures sup."] if c in df]
    print(df[cols].round(1).to_string(index=False))
    print(f"\nTerminé en {time.time() - t0:.1f} s. Fichiers dans {SORTIE}")


if __name__ == "__main__":
    main()
