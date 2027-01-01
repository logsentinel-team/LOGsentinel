# Formats échangés entre les pièces du système. Ils suivent docs/contrats.md : si l'un change, l'autre aussi.
from dataclasses import dataclass, field, asdict
from typing import Optional

COULEURS = ("orange", "rouge")
STATUTS_ALERTE = ("ouverte", "vue", "resolue")
STATUTS_DIAGNOSTIC = ("en_attente", "ok", "sans_trace", "trace_introuvable",
                      "trace_incomplete", "erreur_modele", "incertain")
SOURCES_DETECTION = ("regle_jamais_vu", "regle_maximum", "deeplog", "ocsvm")
EVENEMENTS = [f"E{i}" for i in range(1, 31)]
TYPES_PANNE = ["Data_corruptBlk", "Data_corruptMeta", "Data_cutBlk", "Data_cutMeta", "Data_lossBlk",
               "Data_lossMeta", "Net_disconnectDN", "Proc_killDN", "Proc_suspendDN", "Sys_deadDN",
               "Sys_panicDN"]


class Format:
    def vers_dict(self):
        return asdict(self)


@dataclass
class Ligne(Format):
    horodatage: str
    noeud_id: str
    role: str
    fichier: str
    niveau: str
    composant: str
    message: str
    evenement: Optional[str]
    block_ids: list
    trace_id: Optional[str]


@dataclass
class Span(Format):
    trace_id: str
    span_id: str
    parent_id: Optional[str]
    operation: str
    role: str
    agent: str
    machine: str
    debut: str
    fin: Optional[str]
    duree_ms: Optional[float]
    erreur: Optional[str]
    titre_trace: Optional[str] = None
    ingere_le: Optional[str] = None


@dataclass
class Session(Format):
    session_id: str
    block_id: str
    numero: int
    debut: str
    fin: str
    nb_lignes: int
    compteurs: dict
    trace_ids: list
    score: float
    seuil: float
    decision: str
    alerte_id: Optional[str] = None


@dataclass
class Detection(Format):
    detection_id: str
    horodatage: str
    block_id: str
    session_numero: int
    source: str
    couleur: str
    evenement: Optional[str] = None
    score: Optional[float] = None
    seuil: Optional[float] = None
    details: dict = field(default_factory=dict)


@dataclass
class Diagnostic(Format):
    statut: str = "en_attente"
    type: Optional[str] = None
    confiance: Optional[float] = None
    second_type: Optional[str] = None
    second_confiance: Optional[float] = None
    modele: str = "xgboost_v3"


@dataclass
class Explication(Format):
    etat: str = "en_attente"
    texte: str = ""
    raisons_detection: list = field(default_factory=list)
    raisons_diagnostic: list = field(default_factory=list)
    hesitation: list = field(default_factory=list)
    fiche: dict = field(default_factory=dict)


@dataclass
class Alerte(Format):
    alerte_id: str
    block_id: str
    cree_le: str
    mis_a_jour_le: str
    couleur: str
    statut: str = "ouverte"
    trace_id: Optional[str] = None
    nb_detections: int = 0
    derniere_detection: dict = field(default_factory=dict)
    diagnostic: Diagnostic = field(default_factory=Diagnostic)
    explication: Explication = field(default_factory=Explication)
    historique: list = field(default_factory=list)
