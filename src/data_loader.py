"""Chargement, validation et export des données (CSV, Excel, JSON).

Les données ne sont jamais codées en dur dans les modèles : tout vient de 13 tables.
"""
import io
import json
import os
import zipfile

import pandas as pd

# table -> colonnes obligatoires
COLONNES = {
    "villes": ["id", "nom", "lat", "lon"],
    "routes": ["origine", "destination", "distance_km"],
    "usines": ["id", "nom", "ville", "heures_semaine", "debit_kl_h", "heures_sup_max",
               "cout_heure_sup_tnd", "cout_conditionnement_tnd_kl",
               "cout_stockage_tnd_kl_semaine", "capacite_stockage_kl"],
    "entrepots": ["id", "nom", "ville", "cout_fixe_tnd", "capacite_kl_semaine",
                  "cout_manutention_tnd_kl", "nb_camions"],
    "clients": ["id", "nom", "ville", "type", "lat", "lon", "fenetre_debut_min",
                "fenetre_fin_min", "service_min"],
    "demande_clients": ["client", "produit", "demande_kl_semaine"],
    "produits": ["id", "nom", "cout_lancement_tnd", "temps_lancement_h", "prix_vente_tnd_kl"],
    "matieres": ["id", "nom", "prix_tnd_kg", "stock_kg_semaine", "sucre", "acide", "jus", "co2",
                 "arome"],
    "recettes": ["produit", "matiere", "min_kg_t", "max_kg_t"],
    "specifications": ["produit", "attribut", "min", "max"],
    "saisonnalite": ["semaine", "libelle", "facteur"],
    "vehicules": ["id", "nom", "capacite_kl", "cout_fixe_tournee_tnd", "cout_km_tnd",
                  "vitesse_kmh", "surcout_sous_traitance_tnd"],
    "parametres": ["cle", "valeur", "description"],
}

DESCRIPTIONS = {
    "villes": "Nœuds du réseau routier (coordonnées GPS)",
    "routes": "Tronçons routiers entre villes (distance en km)",
    "usines": "Usines : capacités de production, coûts, stockage",
    "entrepots": "Sites candidats pour les entrepôts : coût fixe, capacité, manutention",
    "clients": "Clients à livrer : localisation, fenêtre horaire, temps de service",
    "demande_clients": "Demande hebdomadaire de base par client et par produit (kL/semaine)",
    "produits": "Produits : coût et temps de lancement de production, prix de vente",
    "matieres": "Matières premières : prix, stock hebdomadaire, composition",
    "recettes": "Matières autorisées par produit, avec bornes en kg par tonne",
    "specifications": "Exigences qualité par produit (sucre, acidité, jus, CO2, arôme)",
    "saisonnalite": "Facteur saisonnier de la demande pour chaque semaine de l'horizon",
    "vehicules": "Camion de livraison : capacité, coûts, vitesse",
    "parametres": "Paramètres globaux du modèle",
}

EXTENSIONS = (".csv", ".xlsx", ".xls", ".json")


class Donnees:
    """Conteneur des 13 tables + quelques accesseurs pratiques."""

    def __init__(self, tables):
        self.tables = {k: v.copy() for k, v in tables.items()}

    def __getattr__(self, nom):
        tables = self.__dict__.get("tables")
        if tables is not None and nom in tables:
            return tables[nom]
        raise AttributeError(nom)

    def copy(self):
        return Donnees(self.tables)

    # --- accesseurs
    @property
    def p(self):
        """Paramètres globaux sous forme de dictionnaire."""
        out = {}
        for cle, val in zip(self.parametres["cle"], self.parametres["valeur"]):
            try:
                out[str(cle)] = float(val)
            except (TypeError, ValueError):
                out[str(cle)] = val
        return out

    @property
    def horizon(self):
        return len(self.saisonnalite)

    def demande_par_client_produit(self):
        piv = self.demande_clients.pivot_table(
            index="client", columns="produit", values="demande_kl_semaine", aggfunc="sum",
            fill_value=0.0)
        piv = piv.reindex(self.clients["id"]).fillna(0.0)
        piv = piv.reindex(columns=list(self.produits["id"]), fill_value=0.0)
        return piv

    def demande_par_client(self):
        return self.demande_par_client_produit().sum(axis=1)

    def ville_coord(self):
        return {r.id: (r.lat, r.lon) for r in self.villes.itertuples()}

    def nom_ville(self, vid):
        m = self.villes.set_index("id")["nom"]
        return m.get(vid, vid)


# --------------------------------------------------------------------------- lecture
def _lire_csv(source):
    df = pd.read_csv(source, sep=None, engine="python", encoding="utf-8-sig")
    df.columns = [str(c).strip() for c in df.columns]
    return df


def charger_dossier(dossier):
    tables = {}
    for nom in COLONNES:
        chemin = os.path.join(dossier, f"{nom}.csv")
        if not os.path.exists(chemin):
            raise FileNotFoundError(f"Fichier manquant : {chemin}")
        tables[nom] = _lire_csv(chemin)
    return Donnees(tables)


def charger_excel(source):
    """Classeur Excel dont chaque feuille porte le nom d'une table."""
    xls = pd.read_excel(source, sheet_name=None)
    tables = {}
    for feuille, df in xls.items():
        nom = str(feuille).strip().lower()
        if nom in COLONNES:
            df.columns = [str(c).strip() for c in df.columns]
            tables[nom] = df
    return tables


def charger_json(source):
    contenu = json.load(source) if hasattr(source, "read") else json.loads(source)
    tables = {}
    for nom, val in contenu.items():
        nom = nom.lower()
        if nom not in COLONNES:
            continue
        if nom == "parametres" and isinstance(val, dict):
            df = pd.DataFrame({"cle": list(val.keys()), "valeur": list(val.values()),
                               "description": ""})
        else:
            df = pd.DataFrame(val)
        tables[nom] = df
    return tables


def charger_fichiers(fichiers, base=None):
    """Assemble des tables à partir de fichiers téléversés.

    `fichiers` : liste d'objets avec `.name` et `.read()`/file-like (Streamlit UploadedFile).
    `base` : Donnees existant utilisé pour compléter les tables absentes.
    Retourne (Donnees, messages).
    """
    tables = {} if base is None else {k: v.copy() for k, v in base.tables.items()}
    messages = []
    for f in fichiers:
        nom_fichier = f.name
        racine, ext = os.path.splitext(nom_fichier.lower())
        try:
            if ext == ".csv":
                if racine in COLONNES:
                    tables[racine] = _lire_csv(f)
                    messages.append(f"Table « {racine} » chargée depuis {nom_fichier}")
                else:
                    messages.append(f"⚠️ {nom_fichier} ignoré : nom de table inconnu")
            elif ext in (".xlsx", ".xls"):
                lus = charger_excel(f)
                tables.update(lus)
                messages.append(f"{len(lus)} table(s) chargée(s) depuis {nom_fichier}")
            elif ext == ".json":
                lus = charger_json(f)
                tables.update(lus)
                messages.append(f"{len(lus)} table(s) chargée(s) depuis {nom_fichier}")
            else:
                messages.append(f"⚠️ {nom_fichier} ignoré : format non supporté")
        except Exception as e:  # noqa: BLE001
            messages.append(f"❌ {nom_fichier} : {e}")
    manquantes = [t for t in COLONNES if t not in tables]
    if manquantes:
        raise ValueError("Tables manquantes : " + ", ".join(manquantes))
    return Donnees(tables), messages


# --------------------------------------------------------------------------- validation
def valider(d):
    """Retourne une liste de (niveau, message) ; niveau in {'erreur', 'avertissement'}."""
    res = []

    def err(m):
        res.append(("erreur", m))

    def warn(m):
        res.append(("avertissement", m))

    for nom, cols in COLONNES.items():
        if nom not in d.tables:
            err(f"Table manquante : {nom}")
            continue
        manq = [c for c in cols if c not in d.tables[nom].columns]
        if manq:
            err(f"Table « {nom} » : colonnes manquantes {manq}")
    if any(n == "erreur" for n, _ in res):
        return res

    villes = set(d.villes["id"])
    for nom, col in [("usines", "ville"), ("entrepots", "ville"), ("clients", "ville")]:
        mauvais = sorted(set(d.tables[nom][col]) - villes)
        if mauvais:
            err(f"Table « {nom} » : villes inconnues {mauvais}")
    for col in ("origine", "destination"):
        mauvais = sorted(set(d.routes[col]) - villes)
        if mauvais:
            err(f"Table « routes » : villes inconnues {mauvais}")
    produits = set(d.produits["id"])
    matieres = set(d.matieres["id"])
    if set(d.demande_clients["produit"]) - produits:
        err("Table « demande_clients » : produit inconnu")
    if set(d.demande_clients["client"]) - set(d.clients["id"]):
        err("Table « demande_clients » : client inconnu")
    if set(d.recettes["produit"]) - produits or set(d.recettes["matiere"]) - matieres:
        err("Table « recettes » : produit ou matière inconnu(e)")
    if set(d.specifications["produit"]) - produits:
        err("Table « specifications » : produit inconnu")
    attr_ok = {"sucre", "acide", "jus", "co2", "arome"}
    if set(d.specifications["attribut"]) - attr_ok:
        err(f"Table « specifications » : attributs autorisés {sorted(attr_ok)}")
    for pid in produits:
        if pid not in set(d.recettes["produit"]):
            err(f"Aucune recette autorisée pour le produit {pid}")
    for nom in ("usines", "entrepots", "clients", "produits", "matieres", "villes"):
        if d.tables[nom]["id"].duplicated().any():
            err(f"Table « {nom} » : identifiants en double")
    for nom, cols in [("entrepots", ["cout_fixe_tnd", "capacite_kl_semaine"]),
                      ("usines", ["heures_semaine", "debit_kl_h"]),
                      ("demande_clients", ["demande_kl_semaine"]),
                      ("routes", ["distance_km"])]:
        for c in cols:
            if (pd.to_numeric(d.tables[nom][c], errors="coerce") < 0).any() or \
                    pd.to_numeric(d.tables[nom][c], errors="coerce").isna().any():
                err(f"Table « {nom} », colonne « {c} » : valeurs négatives ou non numériques")
    if len(d.saisonnalite) < 1:
        err("Table « saisonnalite » vide")
    if res and any(n == "erreur" for n, _ in res):
        return res

    # connexité du graphe
    adj = {v: set() for v in villes}
    for r in d.routes.itertuples():
        adj[r.origine].add(r.destination)
        adj[r.destination].add(r.origine)
    départ = next(iter(villes))
    vus, pile = {départ}, [départ]
    while pile:
        u = pile.pop()
        for w in adj[u]:
            if w not in vus:
                vus.add(w)
                pile.append(w)
    if vus != villes:
        warn("Le réseau routier n'est pas connexe : villes isolées " + str(sorted(villes - vus)))

    q = float(d.vehicules.iloc[0]["capacite_kl"])
    pic = d.saisonnalite["facteur"].max()
    gros = d.demande_par_client() * pic
    if (gros > q).any():
        warn("Certains clients dépassent la capacité d'un camion en semaine de pointe : "
             "leurs livraisons seront scindées en plusieurs visites.")
    cap_tot = d.entrepots["capacite_kl_semaine"].sum()
    if gros.sum() > cap_tot:
        warn("La demande de pointe dépasse la capacité totale des entrepôts.")
    return res


# --------------------------------------------------------------------------- export
def exporter_modele_excel(d):
    """Classeur Excel contenant toutes les tables (modèle d'import)."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        for nom in COLONNES:
            d.tables[nom].to_excel(w, sheet_name=nom, index=False)
    return buf.getvalue()


def exporter_json(d):
    out = {}
    for nom, df in d.tables.items():
        out[nom] = json.loads(df.to_json(orient="records", force_ascii=False))
    return json.dumps(out, ensure_ascii=False, indent=2).encode("utf-8")


def exporter_zip_csv(d):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nom in COLONNES:
            z.writestr(f"{nom}.csv", d.tables[nom].to_csv(index=False, encoding="utf-8-sig"))
    return buf.getvalue()
