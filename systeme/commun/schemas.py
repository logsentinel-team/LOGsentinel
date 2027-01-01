from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class Detection(BaseModel):
    detection_id: str
    block_id: str
    couche: int
    couleur: str  # "rouge" ou "orange"
    score: float
    raison: str = ""
    evenements: list[str] = Field(default_factory=list)
    trace_id: Optional[str] = None
    horodatage: datetime


class EntreeHistorique(BaseModel):
    detection_id: str
    couche: int
    couleur: str
    score: float
    horodatage: datetime
    raison: str = ""
    evenements: list[str] = Field(default_factory=list)


class Diagnostic(BaseModel):
    type: str
    confiance: float
    deuxieme_choix: Optional[str] = None
    hesitant: bool = False
    raisons: list[str] = Field(default_factory=list)   # phrases SHAP


class Alerte(BaseModel):
    alert_id: str
    block_id: str
    couleur: str
    statut: str = "en_attente"
    dernier_score: float
    historique: list[EntreeHistorique] = Field(default_factory=list)
    trace_id: Optional[str] = None
    diagnostic: Optional[Diagnostic] = None
    explication: str = "explication en attente"


class Span(BaseModel):
    trace_id: str
    span_id: str
    parent_id: Optional[str] = None
    operation: str = ""
    fin: Optional[datetime] = None      # None = span pas encore terminé
    recu_a: Optional[datetime] = None   # heure d'arrivée dans l'index