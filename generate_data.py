"""Génération du jeu de données d'exemple (fichiers CSV dans data/).

Domaine : chaîne logistique d'un fabricant de boissons en Tunisie.
Le script est déterministe : relancer `python generate_data.py` régénère les mêmes fichiers.
Les distances routières sont approximées (distance à vol d'oiseau x 1,25).
Vous pouvez remplacer n'importe quel fichier par vos propres données (mêmes colonnes).
"""
import math
import os

import pandas as pd

DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

# --------------------------------------------------------------------------- villes
VILLES = [
    ("V01", "Tunis", 36.8065, 10.1815),
    ("V02", "Bizerte", 37.2744, 9.8739),
    ("V03", "Béja", 36.7256, 9.1817),
    ("V04", "Jendouba", 36.5011, 8.7802),
    ("V05", "Le Kef", 36.1826, 8.7148),
    ("V06", "Nabeul", 36.4561, 10.7376),
    ("V07", "Zaghouan", 36.4029, 10.1429),
    ("V08", "Sousse", 35.8256, 10.6369),
    ("V09", "Monastir", 35.7643, 10.8113),
    ("V10", "Kairouan", 35.6781, 10.0963),
    ("V11", "Sidi Bouzid", 35.0382, 9.4858),
    ("V12", "Sfax", 34.7406, 10.7603),
    ("V13", "Gafsa", 34.4250, 8.7842),
    ("V14", "Gabès", 33.8815, 10.0982),
    ("V15", "Médenine", 33.3549, 10.5055),
    ("V16", "Tozeur", 33.9197, 8.1335),
]

# Routes principales (graphe non orienté)
ROUTES = [
    ("V01", "V02"), ("V01", "V03"), ("V01", "V07"), ("V01", "V06"), ("V01", "V05"),
    ("V02", "V03"), ("V03", "V04"), ("V04", "V05"), ("V03", "V05"),
    ("V07", "V10"), ("V07", "V08"), ("V06", "V08"), ("V08", "V09"), ("V08", "V10"),
    ("V09", "V12"), ("V08", "V12"), ("V10", "V12"), ("V10", "V11"), ("V11", "V12"),
    ("V11", "V13"), ("V12", "V14"), ("V14", "V15"), ("V13", "V14"), ("V13", "V16"),
    ("V14", "V16"), ("V05", "V10"), ("V05", "V11"),
]

# --------------------------------------------------------------------------- usines
USINES = [
    # id, nom, ville, heures/sem, débit kL/h, h. sup. max, coût h. sup., conditionnement TND/kL,
    # stockage TND/kL/sem, capacité stockage kL
    ("U1", "Usine Tunis Nord", "V01", 52, 2.0, 12, 450, 62, 4.0, 160),
    ("U2", "Usine Sfax", "V12", 46, 2.2, 10, 420, 58, 3.6, 150),
]

# --------------------------------------------------------------------------- entrepôts
ENTREPOTS = [
    # id, nom, ville, coût fixe (horizon 12 sem.), capacité kL/sem, manutention TND/kL, nb camions
    ("E1", "Entrepôt Tunis", "V01", 16000, 150, 2.2, 6),
    ("E2", "Entrepôt Bizerte", "V02", 9000, 70, 2.8, 3),
    ("E3", "Entrepôt Nabeul", "V06", 9500, 70, 2.8, 3),
    ("E4", "Entrepôt Sousse", "V08", 13000, 110, 2.5, 5),
    ("E5", "Entrepôt Kairouan", "V10", 7500, 60, 3.0, 3),
    ("E6", "Entrepôt Sfax", "V12", 14000, 110, 2.4, 5),
    ("E7", "Entrepôt Gabès", "V14", 8500, 70, 3.0, 3),
    ("E8", "Entrepôt Gafsa", "V13", 7000, 55, 3.2, 2),
]

# --------------------------------------------------------------------------- clients
# id, nom, ville, type, demande totale kL/sem, fenêtre début, fenêtre fin (min depuis 08h00)
CLIENTS = [
    ("C01", "Carrefour Lac", "V01", "Grande surface", 11, 0, 360),
    ("C02", "Monoprix Menzah", "V01", "Grande surface", 9, 0, 360),
    ("C03", "Magasin Général La Marsa", "V01", "Supérette", 7, 120, 420),
    ("C04", "Grossiste Ben Arous", "V01", "Grossiste", 10, 0, 600),
    ("C05", "Géant Bizerte", "V02", "Grande surface", 7, 0, 360),
    ("C06", "Grossiste Menzel Bourguiba", "V02", "Grossiste", 6, 0, 600),
    ("C07", "Magasin Général Béja", "V03", "Supérette", 6, 120, 420),
    ("C08", "Grossiste Jendouba", "V04", "Grossiste", 5, 0, 600),
    ("C09", "Supérette Le Kef", "V05", "Supérette", 4, 120, 420),
    ("C10", "Hôtels Hammamet", "V06", "Hôtel", 7, 60, 480),
    ("C11", "Grossiste Nabeul", "V06", "Grossiste", 6, 0, 600),
    ("C12", "Zaghouan Distribution", "V07", "Supérette", 3, 120, 420),
    ("C13", "Carrefour Sousse", "V08", "Grande surface", 10, 0, 360),
    ("C14", "Hôtels Port El Kantaoui", "V08", "Hôtel", 7, 60, 480),
    ("C15", "Grossiste Monastir", "V09", "Grossiste", 6, 0, 600),
    ("C16", "Magasin Général Kairouan", "V10", "Grande surface", 6, 0, 360),
    ("C17", "Sidi Bouzid Distribution", "V11", "Supérette", 4, 120, 420),
    ("C18", "Géant Sfax", "V12", "Grande surface", 10, 0, 360),
    ("C19", "Grossiste Sfax", "V12", "Grossiste", 7, 0, 600),
    ("C20", "Gafsa Distribution", "V13", "Supérette", 5, 120, 420),
    ("C21", "Grossiste Gabès", "V14", "Grossiste", 6, 0, 600),
    ("C22", "Médenine Distribution", "V15", "Supérette", 5, 120, 420),
    ("C23", "Hôtels Tozeur", "V16", "Hôtel", 3, 60, 480),
]

# Part de chaque produit dans la demande selon le type de client (P1 nectar, P2 limonade, P3 soda)
MIX = {
    "Grande surface": (0.40, 0.33, 0.27),
    "Grossiste": (0.35, 0.35, 0.30),
    "Supérette": (0.42, 0.33, 0.25),
    "Hôtel": (0.55, 0.30, 0.15),
}

PRODUITS = [
    # id, nom, coût de lancement TND, temps de lancement h, prix de vente TND/kL
    ("P1", "Nectar d'orange", 900, 2.0, 1100),
    ("P2", "Limonade", 750, 1.5, 800),
    ("P3", "Soda fruité", 1100, 2.5, 850),
]

MATIERES = [
    # id, nom, prix TND/kg, stock kg/sem, sucre g/kg, acide g/kg, jus (kg jus-éq/kg), CO2 g/kg, arôme g/kg
    ("M1", "Eau traitée", 0.004, 100000000, 0, 0, 0.0, 0, 0),
    ("M2", "Concentré d'orange", 6.8, 2600, 650, 30, 6.0, 0, 0),
    ("M3", "Concentré de citron", 8.9, 450, 80, 450, 5.0, 0, 0),
    ("M4", "Sucre cristal", 2.4, 12500, 1000, 0, 0.0, 0, 0),
    ("M5", "Sirop de glucose", 2.0, 3000, 700, 0, 0.0, 0, 0),
    ("M6", "Acide citrique", 5.6, 200, 0, 1000, 0.0, 0, 0),
    ("M7", "Arôme naturel", 24.0, 70, 0, 0, 0.0, 0, 1000),
    ("M8", "CO2 alimentaire", 0.9, 300, 0, 0, 0.0, 1000, 0),
]

# Recettes autorisées : (produit, matière, min kg/tonne, max kg/tonne)
RECETTES = [
    ("P1", "M1", 0, 950), ("P1", "M2", 0, 150), ("P1", "M3", 0, 10), ("P1", "M4", 0, 100),
    ("P1", "M5", 0, 50), ("P1", "M6", 0, 3),
    ("P2", "M1", 0, 950), ("P2", "M3", 0, 40), ("P2", "M4", 0, 120), ("P2", "M5", 0, 40),
    ("P2", "M6", 0, 3),
    ("P3", "M1", 0, 950), ("P3", "M2", 0, 80), ("P3", "M4", 0, 120), ("P3", "M5", 0, 60),
    ("P3", "M6", 0, 3), ("P3", "M7", 0, 3), ("P3", "M8", 3, 9),
]

# Spécifications qualité (par kg de produit fini) : (produit, attribut, min, max)
SPECS = [
    ("P1", "jus", 0.25, 0.50), ("P1", "sucre", 90, 115), ("P1", "acide", 2.5, 6.0),
    ("P2", "jus", 0.05, 0.20), ("P2", "sucre", 80, 100), ("P2", "acide", 3.0, 5.0),
    ("P3", "jus", 0.03, 0.10), ("P3", "sucre", 100, 120), ("P3", "acide", 1.0, 2.5),
    ("P3", "co2", 4.0, 7.0), ("P3", "arome", 0.8, 2.0),
]

SAISON = [0.90, 0.92, 0.95, 1.00, 1.08, 1.18, 1.28, 1.35, 1.30, 1.15, 1.00, 0.92]

VEHICULES = [
    # id, nom, capacité kL, coût fixe/tournée, coût/km, vitesse km/h, surcoût sous-traitance
    ("T1", "Camion citerne-palettes 24 kL", 24, 120, 1.5, 60, 180),
]

PARAMETRES = [
    ("cout_km_livraison_tnd_kl_km", 0.35, "Coût de livraison estimé (module B) par kL et par km (tournées partielles, retours à vide, temps de chauffeur)"),
    ("cout_km_approvisionnement_tnd_kl_km", 0.08, "Coût de transport usine -> entrepôt par kL et par km"),
    ("budget_entrepots_tnd", 60000, "Budget maximal d'ouverture des entrepôts (sur l'horizon)"),
    ("max_entrepots", 5, "Nombre maximal d'entrepôts ouverts"),
    ("min_entrepots", 1, "Nombre minimal d'entrepôts ouverts"),
    ("distance_service_max_km", 220, "Distance maximale entre un client et son entrepôt"),
    ("distance_locale_km", 4, "Distance locale entre deux points d'une même ville"),
    ("penalite_vente_perdue_tnd_kl", 1500, "Pénalité par kL de demande non satisfaite"),
    ("penalite_stock_securite_tnd_kl", 1000, "Pénalité par kL de stock de sécurité manquant"),
    ("stock_initial_semaines", 0.3, "Stock initial = fraction d'une semaine de demande"),
    ("stock_securite_semaines", 0.25, "Stock de sécurité final = fraction d'une semaine de demande"),
    ("surcout_achat_spot", 0.35, "Surcoût d'achat au comptant au-delà du stock contractuel"),
    ("duree_journee_min", 600, "Durée maximale d'une tournée (minutes)"),
    ("co2_kg_par_km", 0.85, "Émissions du camion (kg de CO2 par km)"),
]


def haversine(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def ecrire(nom, df):
    df.to_csv(os.path.join(DOSSIER, f"{nom}.csv"), index=False, encoding="utf-8-sig")


def generer():
    os.makedirs(DOSSIER, exist_ok=True)
    villes = pd.DataFrame(VILLES, columns=["id", "nom", "lat", "lon"])
    ecrire("villes", villes)
    coord = {v[0]: (v[2], v[3]) for v in VILLES}

    routes = []
    for a, b in ROUTES:
        d = haversine(*coord[a], *coord[b]) * 1.25
        routes.append((a, b, round(d)))
    ecrire("routes", pd.DataFrame(routes, columns=["origine", "destination", "distance_km"]))

    ecrire("usines", pd.DataFrame(USINES, columns=[
        "id", "nom", "ville", "heures_semaine", "debit_kl_h", "heures_sup_max",
        "cout_heure_sup_tnd", "cout_conditionnement_tnd_kl", "cout_stockage_tnd_kl_semaine",
        "capacite_stockage_kl"]))
    ecrire("entrepots", pd.DataFrame(ENTREPOTS, columns=[
        "id", "nom", "ville", "cout_fixe_tnd", "capacite_kl_semaine",
        "cout_manutention_tnd_kl", "nb_camions"]))

    # Clients : petite dispersion autour de la ville pour la carte
    lignes_clients, lignes_demande = [], []
    for k, (cid, nom, ville, typ, dem, a, b) in enumerate(CLIENTS):
        lat, lon = coord[ville]
        lat += ((k * 37) % 11 - 5) * 0.006
        lon += ((k * 53) % 13 - 6) * 0.006
        service = round(15 + 3 * dem)
        lignes_clients.append((cid, nom, ville, typ, round(lat, 4), round(lon, 4), a, b, service))
        mix = MIX[typ]
        # légère variation reproductible du mélange de produits
        var = ((k * 7) % 5 - 2) * 0.01
        parts = [mix[0] + var, mix[1] - var, mix[2]]
        for (pid, *_), part in zip(PRODUITS, parts):
            lignes_demande.append((cid, pid, round(dem * part, 2)))
    ecrire("clients", pd.DataFrame(lignes_clients, columns=[
        "id", "nom", "ville", "type", "lat", "lon", "fenetre_debut_min", "fenetre_fin_min",
        "service_min"]))
    ecrire("demande_clients", pd.DataFrame(lignes_demande, columns=[
        "client", "produit", "demande_kl_semaine"]))

    ecrire("produits", pd.DataFrame(PRODUITS, columns=[
        "id", "nom", "cout_lancement_tnd", "temps_lancement_h", "prix_vente_tnd_kl"]))
    ecrire("matieres", pd.DataFrame(MATIERES, columns=[
        "id", "nom", "prix_tnd_kg", "stock_kg_semaine", "sucre", "acide", "jus", "co2", "arome"]))
    ecrire("recettes", pd.DataFrame(RECETTES, columns=["produit", "matiere", "min_kg_t", "max_kg_t"]))
    ecrire("specifications", pd.DataFrame(SPECS, columns=["produit", "attribut", "min", "max"]))
    ecrire("saisonnalite", pd.DataFrame(
        [(i + 1, f"S{i + 1}", f) for i, f in enumerate(SAISON)],
        columns=["semaine", "libelle", "facteur"]))
    ecrire("vehicules", pd.DataFrame(VEHICULES, columns=[
        "id", "nom", "capacite_kl", "cout_fixe_tournee_tnd", "cout_km_tnd", "vitesse_kmh",
        "surcout_sous_traitance_tnd"]))
    ecrire("parametres", pd.DataFrame(PARAMETRES, columns=["cle", "valeur", "description"]))
    print(f"Jeu de données généré dans {DOSSIER}")


if __name__ == "__main__":
    generer()
