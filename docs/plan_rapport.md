# Plan du rapport PDF et répartition du travail

## Plan du rapport (barème : modélisation 30 %, interface 25 %, scénarios et rapport 25 %, cohérence 20 %)

1. **Page de garde et équipe** — nom, prénom et photo de chaque membre, rôle de chacun
2. **Domaine d'application** — chaîne logistique d'un fabricant de boissons en Tunisie ; schéma des modules et des flux de données (reprendre le schéma de la page d'accueil)
3. **Modèles mathématiques** — un par module (ensembles, paramètres, variables, fonction objectif, contraintes, type PL / PLNE / PLM) : reprendre `docs/modeles_mathematiques.md`
4. **Données** — description des 13 tables, origine des valeurs, hypothèses (voir l'avertissement du README)
5. **Implémentation** — architecture du code, Gurobi, chargement des données, validation
6. **Interface** — captures d'écran de chaque page et explication du parcours utilisateur
7. **Scénarios et analyse** — tableau de comparaison, graphiques, interprétation (voir ci-dessous)
8. **Limites et améliorations**
9. **Annexes** — extraits de code, instructions de reproduction

## Scénarios fournis et résultats (jeu de données d'exemple)

Résultats obtenus avec `python run_demo.py` (coût total sur 12 semaines, écart par rapport à la base) :

| Scénario | Coût total (TND) | Écart | Entrepôts ouverts |
|---|---|---|---|
| Base | 951 266 | — | E1, E5, E7, E8 |
| Transport +30 % | 977 157 | +2,7 % | E1, E4, E6, E7, E8 |
| Panne entrepôt Tunis | 988 313 | +3,9 % | E2, E3, E6, E7, E8 |
| Demande +20 % | 1 201 100 | +26,3 % | E1, E4, E6, E7, E8 |
| Sucre +40 % | 1 094 876 | +15,1 % | E1, E5, E7, E8 |
| Budget serré (32 000 TND) | 995 721 | +4,7 % | E1, E7, E8 |
| Route Tunis–Zaghouan coupée | 952 614 | +0,1 % | E1, E5, E7, E8 |
| Usines −15 % de capacité | 973 777 | +2,4 % | E1, E5, E7, E8 |

À commenter dans le rapport (faits lus dans les résultats, à vérifier et approfondir avec les graphiques de l'application) :

- **Le réseau d'entrepôts change** quand le transport renchérit, quand une panne survient ou quand la demande augmente : le modèle B rouvre ou déplace des sites. À l'inverse, une hausse du prix du sucre ne change pas le réseau, elle ne touche que le coût des matières.
- **Le budget est une contrainte active** : à 32 000 TND le réseau passe à 3 entrepôts (E1, E7, E8) et les camions parcourent plus de kilomètres ; à 31 000 TND aucun réseau n'est réalisable (modèle infaisable, l'application l'affiche clairement).
- **Une route coupée a peu d'effet** sur le coût mais change les itinéraires (module A puis D).
- **Les heures supplémentaires** servent de variable d'ajustement quand la demande ou la capacité varie (voir colonne « Heures sup. » du tableau de comparaison).

Pistes d'analyse supplémentaires : sensibilité du budget (courbe coût en fonction du budget), valeur marginale des matières (prix duaux du module C1), comparaison coût de livraison estimé par B et coût réel calculé par D.

## Répartition proposée pour 8 personnes

| Membre | Responsabilité | Fichiers |
|---|---|---|
| 1 | Module A (réseau) + validation des données | `module_a_reseau.py`, `data_loader.py` |
| 2 | Module B (localisation) | `module_b_localisation.py` |
| 3 | Module C1 (mélange) | `module_c1_melange.py` |
| 4 | Module C2 (production) | `module_c2_production.py` |
| 5 | Module D (tournées) | `module_d_tournees.py` |
| 6 | Interface Streamlit, pages Données et Optimisation | `app.py` |
| 7 | Visualisations, carte, tableau de bord, scénarios | `visualisations.py`, `scenarios.py` |
| 8 | Rapport, jeu de données, tests, README | `docs/`, `generate_data.py`, `tests/` |

**Chaque membre doit pouvoir expliquer son module à l'oral** : le modèle mathématique, chaque contrainte, et ce que le module reçoit et transmet. Chacun rédige la section « modèle mathématique » de son module dans le rapport.

## Calendrier (rendu avant le 12 décembre 2026, 23 h 59)

| Date | Tâche |
|---|---|
| 2–3 déc. | Lire le code, installer l'environnement, répartir les modules, choisir et corriger les données |
| 4–6 déc. | Chaque membre étudie et adapte son module (contraintes supplémentaires, données réelles) |
| 7–8 déc. | Intégration, interface, tests |
| 9–10 déc. | Scénarios, analyse, captures d'écran |
| 11 déc. | Rédaction du rapport, relecture, README |
| 12 déc. | Envoi dans la journée, sans attendre 23 h 59 |

## Points d'attention avant le rendu

- Remplacer ou documenter les données fictives (source, hypothèses).
- Vérifier que `pip install -r requirements.txt` puis `streamlit run app.py` fonctionnent sur une machine propre.
- Relancer `pytest -q` après chaque modification d'un module.
- Ne pas oublier les photos des membres dans le rapport.
