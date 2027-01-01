from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class Detection(BaseModel):
    detection_id: str
    horodatage: datetime
    block_id: str
    session_numero: int
    source: str
    couleur: str
    evenement: Optional[str] = None
    score: Optional[float] = None
    seuil: Optional[float] = None
    details: dict[str, Any] = Field(default_factory=dict)


class EntreeHistorique(BaseModel):
    detection_id: str
    horodatage: datetime
    source: str
    couleur: str
    resume: str


class Diagnostic(BaseModel):
    statut: str = "en_attente"
    type: Optional[str] = None
    confiance: Optional[float] = None
    second_type: Optional[str] = None
    second_confiance: Optional[float] = None
    modele: str = "xgboost_v3"


class Explication(BaseModel):
    etat: str = "en_attente"
    texte: str = ""
    raisons_detection: list[dict[str, Any]] = Field(default_factory=list)
    raisons_diagnostic: list[dict[str, Any]] = Field(default_factory=list)
    hesitation: list[dict[str, Any]] = Field(default_factory=list)
    fiche: dict[str, Any] = Field(default_factory=dict)


class Alerte(BaseModel):
    alerte_id: str
    block_id: str
    cree_le: datetime
    mis_a_jour_le: datetime
    couleur: str
    statut: str = "ouverte"
    trace_id: Optional[str] = None
    nb_detections: int = 0
    derniere_detection: dict[str, Any] = Field(default_factory=dict)
    historique: list[EntreeHistorique] = Field(default_factory=list)
    diagnostic: Diagnostic = Field(default_factory=Diagnostic)
    explication: Explication = Field(default_factory=Explication)


class Span(BaseModel):
    trace_id: str
    span_id: str
    parent_id: Optional[str] = None
    operation: str = ""
    role: str
    agent: str
    machine: str
    debut: datetime
    fin: Optional[datetime] = None
    duree_ms: Optional[float] = None
    erreur: Optional[str] = None
    titre_trace: Optional[str] = None
    ingere_le: Optional[datetime] = None
