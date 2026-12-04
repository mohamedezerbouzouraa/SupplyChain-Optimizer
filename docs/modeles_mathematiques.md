# Modèles mathématiques

Les formulations ci-dessous correspondent exactement au code des fichiers `src/module_*.py`.
Elles servent de base à la partie « modèle mathématique » du rapport (ensembles, paramètres,
variables, objectif, contraintes).

Horizon : T = 12 semaines. Unités : kL (kilolitres), TND (dinars tunisiens), km, minutes, heures.

---

## Module A — Plus courts chemins (PLNE)

**Rôle.** Calculer la distance routière entre chaque couple de villes. Sortie : matrice `d_ij` utilisée par B et D.

**Ensembles.** N villes ; A arcs orientés (chaque route est utilisée dans les deux sens).

**Paramètres.** `d_ij` : longueur de l'arc (i,j) en km.

**Variables.** `x_ij ∈ {0,1}` : 1 si l'arc (i,j) est emprunté.

Pour chaque couple (s, t) :

```
min   Σ_(i,j)∈A  d_ij · x_ij

s.c.  Σ_j x_ij − Σ_j x_ji = 1     si i = s        (origine)
      Σ_j x_ij − Σ_j x_ji = −1    si i = t        (destination)
      Σ_j x_ij − Σ_j x_ji = 0     sinon           (conservation du flot)
      x_ij ∈ {0,1}
```

Le modèle est construit une fois ; seul le second membre change d'un couple à l'autre (16 villes → 120 résolutions).
Une route coupée (scénario) est simplement retirée de A.

---

## Module B — Localisation des entrepôts et affectation des clients (PLNE avec flux continus)

**Rôle.** Choisir les entrepôts à ouvrir, affecter chaque client à un seul entrepôt, et dimensionner les flux usine → entrepôt.

**Ensembles.** I clients, J entrepôts candidats, U usines.

**Paramètres.**

| Symbole | Sens |
|---|---|
| `V_i` | volume du client i sur l'horizon = demande hebdomadaire × Σ_t facteur saisonnier_t (kL) |
| `D_i` | demande du client i en semaine de pointe = demande hebdomadaire × max_t facteur saisonnier (kL/sem) |
| `F_j` | coût fixe d'ouverture de l'entrepôt j (TND) |
| `Cap_j` | capacité de l'entrepôt j (kL/sem) |
| `h_j` | coût de manutention (TND/kL) |
| `c_ij` | coût de livraison estimé = (TND/kL/km) × `dist(i,j)` × facteur transport |
| `e_uj` | coût d'approvisionnement de j depuis l'usine u = (TND/kL/km) × `dist(u,j)` × facteur transport |
| `CapU_u` | capacité de l'usine u sur l'horizon (kL) = 0,9 × (heures normales + heures sup. max) × débit × T |
| `Bud`, `Nmin`, `Nmax`, `Dmax` | budget d'ouverture, nombre min/max d'entrepôts, distance de service maximale |

**Variables.**
`y_j ∈ {0,1}` : j est ouvert · `z_ij ∈ {0,1}` : i est servi par j · `f_uj ≥ 0` : volume expédié de u vers j (continu).

```
min   Σ_j F_j y_j  +  Σ_ij (c_ij + h_j) V_i z_ij  +  Σ_uj e_uj f_uj

s.c.  (1)  Σ_j z_ij = 1                          ∀ i      chaque client est servi, par un seul entrepôt
      (2)  z_ij ≤ y_j                            ∀ i,j    service uniquement depuis un site ouvert
      (3)  Σ_i D_i z_ij ≤ Cap_j y_j              ∀ j      capacité en semaine de pointe
      (4)  Σ_j F_j y_j ≤ Bud                              budget d'ouverture
      (5)  Nmin ≤ Σ_j y_j ≤ Nmax                          nombre de sites
      (6)  z_ij = 0  si dist(i,j) > Dmax                  distance de service maximale
      (7)  Σ_u f_uj = Σ_i V_i z_ij               ∀ j      conservation du flux à l'entrepôt
      (8)  Σ_j f_uj ≤ CapU_u                     ∀ u      capacité des usines
      (9)  y_j = 0 (panne)   ;   y_j = 1 (ouverture imposée)
```

**Type** : PLM — variables binaires (y, z) et continues (f).
**Sorties** : entrepôts ouverts, affectation (→ D), volumes par produit (→ C1), flux par usine (→ C2).

---

## Module C1 — Mélange des matières premières (PL)

**Rôle.** Trouver, pour chaque produit, la recette de coût minimal qui respecte les exigences qualité, avec des stocks de matières partagés entre produits.

**Ensembles.** K produits, R matières, Q attributs qualité (sucre, acide, jus, CO₂, arôme).

**Paramètres.** `p_r` prix (TND/kg) · `St_r` stock contractuel hebdomadaire (kg) · `a_rq` teneur de r en q ·
`[lo_kr, hi_kr]` bornes de la recette (kg/tonne) · `[mn_kq, mx_kq]` exigence qualité (par kg de produit) ·
`W_k` volume hebdomadaire moyen du produit k (kL ≈ tonnes, **fourni par B**) · `θ` surcoût d'achat au comptant.

**Variables.** `x_kr ≥ 0` kg de la matière r par tonne de produit k · `e_r ≥ 0` kg achetés au comptant.

```
min   Σ_k W_k Σ_r p_r x_kr  +  θ Σ_r p_r e_r

s.c.  (1)  Σ_r x_kr = 1000                             ∀ k      bilan matière (1 tonne)
      (2)  mn_kq ≤ (1/1000) Σ_r a_rq x_kr ≤ mx_kq      ∀ k,q    qualité
      (3)  lo_kr ≤ x_kr ≤ hi_kr                        ∀ k,r    recette autorisée
      (4)  Σ_k W_k x_kr ≤ St_r + e_r                   ∀ r      stock hebdomadaire partagé
```

**Type** : PL (toutes les variables sont continues).
Les prix duaux de (4) donnent la **valeur marginale d'un kg de stock supplémentaire** (affichée dans l'interface).
**Sortie** : coût des matières par kL de produit, `v_k` (→ C2).

---

## Module C2 — Plan de production multi-produits avec coûts de lancement (PLM)

**Rôle.** Planifier la production de chaque usine, semaine par semaine, en arbitrant lancements, stocks et heures supplémentaires.

**Ensembles.** U usines, K produits, T = {1..12}.

**Paramètres.** `d_ukt` demande (kL, **fournie par B**, répartie selon les flux usine → entrepôt, avec saisonnalité) ·
`v_k` coût des matières par kL (**fourni par C1**) · `g_u` conditionnement · `h_u` stockage · `S_u` capacité de stockage ·
`H_u` heures normales/sem · `O_u` heures sup. max · `co_u` coût de l'heure sup. · `r_u` débit (kL/h) ·
`A_k` coût de lancement · `τ_k` temps de lancement (h) · `π` pénalité de vente perdue · `π_s` pénalité de stock de sécurité manquant ·
`s0_uk` stock initial · `SS_uk` stock de sécurité final.

**Variables.**
`q_ukt ≥ 0` production · `s_ukt ≥ 0` stock de fin de semaine · `l_ukt ≥ 0` demande non satisfaite ·
`o_ut ≥ 0` heures supplémentaires · `w_uk ≥ 0` manque de stock de sécurité final ·
`u_ukt ∈ {0,1}` lancement de la production du produit k à la semaine t.

```
min   Σ (v_k + g_u) q_ukt  +  Σ A_k u_ukt  +  Σ h_u s_ukt  +  Σ co_u o_ut  +  π Σ l_ukt  +  π_s Σ w_uk

s.c.  (1)  s_uk,t−1 + q_ukt − s_ukt = d_ukt − l_ukt             ∀ u,k,t   bilan de stock (s_uk,0 = s0_uk)
      (2)  q_ukt ≤ M_uk · u_ukt                                  ∀ u,k,t   production ⇒ lancement
      (3)  Σ_k ( q_ukt / r_u + τ_k u_ukt ) ≤ H_u + o_ut          ∀ u,t     capacité horaire
      (4)  o_ut ≤ O_u                                            ∀ u,t
      (5)  Σ_k s_ukt ≤ S_u                                       ∀ u,t     capacité de stockage
      (6)  l_ukt ≤ d_ukt
      (7)  s_uk,T + w_uk ≥ SS_uk                                 ∀ u,k     stock de sécurité final
```

`M_uk = (H_u + O_u − τ_k) · r_u` : plus grande production possible en une semaine.

**Type** : PLM — dimensionnement de lots avec coûts fixes de lancement.

---

## Module D — Tournées de véhicules avec capacités et fenêtres de temps (PLNE)

**Rôle.** Pour chaque entrepôt ouvert, construire les tournées de livraison de la semaine de référence (pointe ou moyenne).

**Ensembles.** Visites 1..N (un client dont la demande dépasse un camion est scindé en plusieurs visites) ;
nœud 0 = départ de l'entrepôt, nœud N+1 = retour.

**Paramètres.** `q_i` quantité à livrer (kL) · `Q` capacité du camion (24 kL) · `d_ij` distance (km, **module A**) ·
`τ_ij = d_ij / vitesse` (min) · `s_i` temps de service · `[a_i, b_i]` fenêtre de temps · `Tmax` durée de la journée ·
`c` coût/km · `F` coût fixe par tournée · `G` surcoût de sous-traitance · `m` camions de l'entrepôt.

**Variables.**
`x_ij ∈ {0,1}` : le camion va de i à j · `ℓ_i ∈ [q_i, Q]` : charge cumulée livrée jusqu'à i inclus ·
`t_i ∈ [a_i, b_i]` : début du service · `extra ≥ 0` : camions sous-traités.

```
min   c Σ d_ij x_ij  +  F Σ_j x_0j  +  G · extra

s.c.  (1)  Σ_j x_ij = 1   et   Σ_h x_hi = 1                    ∀ client i   une seule visite
      (2)  ℓ_j ≥ ℓ_i + q_j − Q (1 − x_ij)                       ∀ (i,j)      capacité + élimination des sous-tours
      (3)  t_j ≥ t_i + s_i + τ_ij − M_ij (1 − x_ij)              ∀ (i,j)      temps + élimination des sous-tours
      (4)  t_{N+1} ≤ Tmax                                                    durée de la journée
      (5)  extra ≥ Σ_j x_0j − m                                              flotte propre limitée
```

Les arcs impossibles (charge cumulée > Q ou fenêtre de temps non tenable) sont supprimés avant la résolution.
Une solution de départ (une tournée par client) garantit une solution réalisable.

**Type** : PLNE (formulation de Miller–Tucker–Zemlin).

---

## Enchaînement et données échangées

| De → Vers | Donnée transmise |
|---|---|
| A → B, D | matrice des distances routières, chemins |
| B → C1 | volume hebdomadaire moyen par produit `W_k` |
| B → C2 | demande par usine, produit et semaine `d_ukt` |
| C1 → C2 | coût des matières par kL `v_k` |
| B → D | entrepôts ouverts et clients de chacun |

## Hypothèses et limites à discuter dans le rapport

- Les données du jeu d'exemple sont **fictives** (distances routières ≈ distance à vol d'oiseau × 1,25) ; à remplacer par des données réelles.
- Le coût de livraison dans B est une **approximation linéaire** (coût × distance × volume). Le coût réel est calculé ensuite par D, sans retour d'information vers B.
- C2 est résolu usine par usine ; la demande est répartie entre usines selon les proportions de flux décidées par B.
- D est résolu pour **une semaine de référence** (pointe par défaut) puis extrapolé à l'horizon avec le facteur saisonnier.
- Un seul type de camion, une seule journée par tournée.
- La licence Gurobi installée par `pip` est limitée à 2000 variables ; les modèles de cet exemple restent largement en dessous.
