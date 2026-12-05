# Aide à la décision pour une chaîne logistique de boissons

Projet de Recherche Opérationnelle (GL3) : cinq modèles d'optimisation **reliés entre eux** (PL, PLNE, PLM),
résolus avec **Gurobi** et présentés dans une application **Streamlit**.

## Les modules

| Module | Problème | Type | Reçoit | Transmet |
|---|---|---|---|---|
| **A** Réseau routier | Plus courts chemins entre 16 villes | PLNE | routes | distances → B, D |
| **B** Localisation | Quels entrepôts ouvrir, quel client est servi par lequel, flux usine → entrepôt | PLM (binaires + continues) | A | entrepôts, clients affectés, volumes → C1, C2, D |
| **C1** Mélange | Recette de coût minimal respectant la qualité, stocks partagés | PL | B | coût matières par kL → C2 |
| **C2** Production | Plan sur 12 semaines avec coûts de lancement, stocks, heures sup. | PLM | B, C1 | plan, coûts |
| **D** Tournées | Itinéraires des camions avec capacités et fenêtres de temps | PLNE | A, B | tournées, distances |

Les formulations mathématiques complètes sont dans [`docs/modeles_mathematiques.md`](docs/modeles_mathematiques.md).

## Installation

Python 3.10 ou plus récent.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

**Gurobi.** `pip install gurobipy` installe une licence d'évaluation limitée à 2000 variables, suffisante pour
le jeu de données d'exemple (les modèles ont entre 26 et 318 variables). Pour des données plus grandes, demandez
une **licence académique gratuite** avec votre adresse universitaire (site de Gurobi, rubrique « Academic license »)
puis activez-la avec `grbgetkey`.

## Utilisation

```bash
streamlit run app.py          # l'interface (s'ouvre dans le navigateur)
python run_demo.py            # sans interface : 8 scénarios, résultats dans exports/
pytest -q                     # 20 tests
python generate_data.py       # régénère les fichiers CSV d'exemple (optionnel)
```

### Les pages de l'application

1. **Accueil** : schéma de la chaîne et lancement du scénario de base
2. **Données** : consultation des 13 tables, validation, import CSV / Excel / JSON
3. **Optimisation** : hypothèses réglables (demande, coûts, budget, pannes, routes coupées…), résultats module par module
4. **Carte** : vue schématique (hors ligne) et carte interactive Folium (demande Internet pour le fond de carte)
5. **Tableau de bord** : KPI, répartition des coûts, production, stocks, entrepôts
6. **Scénarios** : 8 scénarios prédéfinis + un personnalisé, comparaison côte à côte
7. **Export** : Excel, CSV (ZIP), JSON

## Données

Aucune donnée n'est écrite dans le code des modèles : tout est lu dans `data/` (13 fichiers CSV). Pour utiliser vos
propres données, gardez les mêmes colonnes (voir l'onglet « Données » de l'application, qui décrit chaque table)
et importez vos fichiers depuis l'interface ou remplacez les CSV du dossier `data/`.

| Fichier | Contenu |
|---|---|
| `villes`, `routes` | réseau routier (coordonnées, distances) |
| `usines`, `entrepots` | capacités, coûts, coûts fixes d'ouverture |
| `clients`, `demande_clients` | localisation, fenêtres horaires, demande par produit |
| `produits`, `matieres`, `recettes`, `specifications` | produits, matières premières, recettes autorisées, exigences qualité |
| `saisonnalite` | facteur de demande de chaque semaine de l'horizon |
| `vehicules`, `parametres` | camion, paramètres globaux |

> **Les données fournies sont fictives** (distances routières ≈ distance à vol d'oiseau × 1,25, demandes et coûts inventés
> mais vraisemblables). Elles servent à démontrer l'outil ; remplacez-les par des données réelles ou documentées
> pour votre rapport.

## Arborescence

```
app.py                  interface Streamlit
run_demo.py             exécution en ligne de commande
generate_data.py        génération des CSV d'exemple
data/                   13 fichiers CSV
src/
  module_a_reseau.py        A · plus courts chemins
  module_b_localisation.py  B · localisation / affectation
  module_c1_melange.py      C1 · mélange (PL)
  module_c2_production.py   C2 · production (PLM)
  module_d_tournees.py      D · tournées (PLNE)
  pipeline.py               enchaînement A→B→C1→C2→D, KPI, exports
  scenarios.py              scénarios prédéfinis et comparaison
  data_loader.py            chargement, validation, import/export
  visualisations.py         graphiques Plotly et cartes
  parametres.py             hypothèses d'un scénario
tests/                  tests pytest
docs/                   modèles mathématiques, plan du rapport
exports/                résultats générés par run_demo.py
```

## Reproduire les résultats du rapport

```bash
pip install -r requirements.txt
python run_demo.py        # exports/comparaison_scenarios.csv et exports/resultats_base.xlsx
streamlit run app.py      # captures d'écran de l'interface
```

Les résultats sont déterministes : Gurobi converge vers la même valeur optimale (ou un écart d'optimalité
affiché dans l'interface) à chaque exécution. Les temps de calcul varient selon la machine.
