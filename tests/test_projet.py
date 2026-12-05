"""Tests : validation des données, faisabilité des solutions, cohérence entre modules.

Lancer :  pytest -q
"""
import io
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import data_loader as dl  # noqa: E402
from src.parametres import Parametres  # noqa: E402
from src.pipeline import executer, exporter_excel, tables_resultats  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
TOL = 1e-6


@pytest.fixture(scope="module")
def donnees():
    return dl.charger_dossier(DATA)


@pytest.fixture(scope="module")
def base(donnees):
    r = executer(donnees, Parametres())
    assert r["statut"] == "ok"
    return r


# --------------------------------------------------------------------------- données
def test_jeu_de_donnees_valide(donnees):
    assert [m for n, m in dl.valider(donnees) if n == "erreur"] == []


def test_validation_detecte_ville_inconnue(donnees):
    d = donnees.copy()
    d.tables["clients"].loc[0, "ville"] = "V99"
    assert any("villes inconnues" in m for n, m in dl.valider(d) if n == "erreur")


def test_validation_detecte_colonne_manquante(donnees):
    d = donnees.copy()
    d.tables["entrepots"] = d.tables["entrepots"].drop(columns=["cout_fixe_tnd"])
    assert any("colonnes manquantes" in m for n, m in dl.valider(d))


def test_import_excel_aller_retour(donnees):
    contenu = dl.exporter_modele_excel(donnees)

    class F(io.BytesIO):
        name = "donnees.xlsx"

    nouv, _ = dl.charger_fichiers([F(contenu)])
    assert [m for n, m in dl.valider(nouv) if n == "erreur"] == []
    assert len(nouv.clients) == len(donnees.clients)


def test_import_json_aller_retour(donnees):
    contenu = dl.exporter_json(donnees)

    class F(io.BytesIO):
        name = "donnees.json"

    nouv, _ = dl.charger_fichiers([F(contenu)])
    assert len(nouv.entrepots) == len(donnees.entrepots)
    assert nouv.p["max_entrepots"] == donnees.p["max_entrepots"]


# --------------------------------------------------------------------------- module A
def test_A_distances(base, donnees):
    D = base["A"]["dist"]
    assert np.allclose(D.values, D.values.T)
    assert (np.diag(D.values) == 0).all()
    n = len(D)
    a = D.values
    for k in range(n):  # inégalité triangulaire
        assert (a <= a[:, [k]] + a[[k], :] + 1e-6).all()
    # jamais plus long que la route directe
    for r in donnees.routes.itertuples():
        assert D.loc[r.origine, r.destination] <= r.distance_km + TOL


def test_A_route_coupee_rallonge(donnees):
    r0 = executer(donnees, Parametres())
    r1 = executer(donnees, Parametres(routes_fermees=[["V01", "V07"]]))
    assert r1["A"]["dist"].values.sum() >= r0["A"]["dist"].values.sum() - TOL


# --------------------------------------------------------------------------- module B
def test_B_contraintes(base, donnees):
    B = base["B"]
    aff = B["affectation"]
    assert sorted(aff["client"]) == sorted(donnees.clients["id"])  # chaque client servi une fois
    assert set(aff["entrepot"]) <= set(B["ouverts"])
    P = donnees.p
    assert len(B["ouverts"]) <= P["max_entrepots"]
    fixe = donnees.entrepots.set_index("id").loc[B["ouverts"], "cout_fixe_tnd"].sum()
    assert fixe <= P["budget_entrepots_tnd"] + TOL
    assert (B["entrepots"].query("ouvert")["utilisation"] <= 1 + TOL).all()
    assert (aff["distance_km"] <= P["distance_service_max_km"] + TOL).all()
    # flux usine -> entrepôt = volume servi
    sorties = B["flux"].groupby("entrepot")["volume_horizon_kl"].sum()
    servi = aff.groupby("entrepot")["volume_horizon_kl"].sum()
    assert np.allclose(sorties.reindex(servi.index).values, servi.values, atol=1e-4)


def test_B_panne_et_forcage(donnees):
    r = executer(donnees, Parametres(entrepots_fermes=["E1"]))
    assert r["statut"] == "ok" and "E1" not in r["B"]["ouverts"]
    r = executer(donnees, Parametres(entrepots_forces=["E2"]))
    assert "E2" in r["B"]["ouverts"]


def test_B_infaisable_ne_leve_pas_exception(donnees):
    r = executer(donnees, Parametres(budget_entrepots=5000.0))
    assert r["statut"] == "echec" and r["erreur"][0] == "B"


# --------------------------------------------------------------------------- module C1
def test_C1_recettes(base, donnees):
    C1 = base["C1"]
    rec = C1["recettes"]
    assert np.allclose(rec.sum(axis=1).values, 1000.0, atol=1e-4)  # 1 tonne
    for s in C1["qualite"].itertuples():
        assert s.valeur >= s.min - 1e-5 and s.valeur <= s.max + 1e-5
    for r in donnees.recettes.itertuples():
        assert r.min_kg_t - 1e-6 <= rec.loc[r.produit, r.matiere] <= r.max_kg_t + 1e-6
    conso = C1["consommation"]
    assert (conso["consommation_kg_sem"] <= conso["stock_kg_sem"] + conso["achat_spot_kg_sem"] + 1e-4).all()


def test_C1_prix_matieres_augmentent_cout(donnees, base):
    r = executer(donnees, Parametres(prix_matieres_specifiques={"M4": 1.5}))
    for k, v in base["C1"]["cout_par_kl"].items():
        assert r["C1"]["cout_par_kl"][k] >= v - TOL


# --------------------------------------------------------------------------- module C2
def test_C2_bilan_stock_et_capacite(base, donnees):
    C2 = base["C2"]
    plan = C2["plan"]
    P = donnees.p
    us = donnees.usines.set_index("id")
    for (u, k), g in plan.groupby(["usine", "produit"]):
        g = g.sort_values("semaine")
        moy = g["demande_kl"].mean()
        stock = P["stock_initial_semaines"] * moy
        for row in g.itertuples():
            stock = stock + row.production_kl - row.demande_kl + row.non_satisfait_kl
            assert abs(stock - row.stock_fin_kl) < 1e-4
            if row.production_kl > 1e-6:
                assert row.lancement == 1  # pas de production sans lancement
    cap = C2["capacite"]
    for row in cap.itertuples():
        total = row.heures_production + row.heures_lancement
        assert total <= row.heures_normales + row.heures_sup + 1e-4
        assert row.heures_sup <= us.at[row.usine, "heures_sup_max"] + 1e-4


def test_C2_demande_vient_de_B(base, donnees):
    """La demande planifiée en production = demande servie par les entrepôts (module B)."""
    attendu = (donnees.demande_par_client().sum()) * donnees.saisonnalite["facteur"].sum()
    assert abs(base["C2"]["demande_totale_kl"] - attendu) < 1e-3


# --------------------------------------------------------------------------- module D
def test_D_tournees_realisables(base, donnees):
    D = base["D"]
    Q = donnees.vehicules.iloc[0]["capacite_kl"]
    fact = D["facteur_semaine"]
    dem = donnees.demande_par_client() * fact
    visites = D["etapes"].groupby("client")["livraison_kl"].sum()
    assert np.allclose(visites.reindex(dem.index).values, dem.values, atol=1e-4)  # tout est livré
    assert (D["tournees"]["charge_kl"] <= Q + TOL).all()
    assert (D["tournees"]["duree_min"] <= donnees.p["duree_journee_min"] + 120).all()
    # clients des tournées = clients affectés à l'entrepôt
    aff = base["B"]["affectation"].set_index("client")["entrepot"]
    for e in D["etapes"].itertuples():
        assert aff[e.client] == e.entrepot
    # fenêtres de temps respectées
    for e in D["etapes"].itertuples():
        deb, fin = e.fenetre.split("-")
        h = lambda s: int(s[:2]) * 60 + int(s[3:])  # noqa: E731
        assert h(deb) - 1 <= h(e.arrivee) <= h(fin) + 1 or h(e.arrivee) <= h(deb) + 1


# --------------------------------------------------------------------------- pipeline / scénarios
def test_kpi_coherents(base):
    k = base["kpi"]
    assert abs(sum(k["cout_par_poste"].values()) - k["cout_total"]) < 1e-4
    assert 0 <= k["taux_service"] <= 1
    assert k["nb_entrepots"] == len(base["B"]["ouverts"])


def test_transport_plus_cher_coute_plus(donnees, base):
    r = executer(donnees, Parametres(facteur_transport=1.3))
    assert r["statut"] == "ok"
    assert r["kpi"]["cout_total"] >= base["kpi"]["cout_total"] - 1e-3


def test_demande_plus_forte_coute_plus(donnees, base):
    r = executer(donnees, Parametres(facteur_demande=1.2))
    assert r["kpi"]["cout_total"] > base["kpi"]["cout_total"]


def test_budget_serre_change_le_reseau(donnees, base):
    r = executer(donnees, Parametres(budget_entrepots=32000.0))
    assert r["statut"] == "ok"
    assert r["kpi"]["nb_entrepots"] < base["kpi"]["nb_entrepots"]
    assert r["kpi"]["cout_total"] > base["kpi"]["cout_total"]  # contrainte active -> coût plus élevé


def test_exports(base, donnees):
    tables = tables_resultats(donnees, base)
    assert {"kpi", "couts", "plan_production", "tournees"} <= set(tables)
    assert len(exporter_excel(donnees, base)) > 1000
