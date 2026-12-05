"""Paramètres d'un scénario (hypothèses que l'utilisateur peut modifier)."""
from dataclasses import asdict, dataclass, field, fields
from typing import List, Optional


@dataclass
class Parametres:
    nom: str = "Base"
    description: str = "Situation de référence"
    # --- multiplicateurs globaux
    facteur_transport: float = 1.0          # coûts de transport (appro., livraison, km camion)
    facteur_demande: float = 1.0            # demande de tous les clients
    facteur_capacite_usine: float = 1.0     # heures de production disponibles
    facteur_capacite_entrepot: float = 1.0  # capacités des entrepôts
    facteur_prix_matieres: float = 1.0      # prix de toutes les matières premières
    prix_matieres_specifiques: dict = field(default_factory=dict)  # ex. {"M4": 1.4}
    # --- localisation
    budget_entrepots: Optional[float] = None
    max_entrepots: Optional[int] = None
    min_entrepots: Optional[int] = None
    distance_service_max: Optional[float] = None
    entrepots_fermes: List[str] = field(default_factory=list)   # pannes (ids ou "AUTO_PRINCIPAL")
    entrepots_forces: List[str] = field(default_factory=list)   # ouverture imposée
    routes_fermees: List[List[str]] = field(default_factory=list)  # [["V01", "V02"], ...]
    # --- tournées
    semaine_reference: str = "pointe"       # "pointe" ou "moyenne"
    fenetres_temps: bool = True
    temps_limite_tournees: float = 15.0     # secondes par entrepôt
    ecart_mip_tournees: float = 0.02

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        noms = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in noms})

    def modifie(self, **kw):
        d = self.to_dict()
        d.update(kw)
        return Parametres.from_dict(d)
