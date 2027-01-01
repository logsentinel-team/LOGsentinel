"""Construction de l'objet explication conforme à ALE-07."""
import json
import logging
from typing import Optional

from commun import statuts
from commun.config import chemin
from commun.schemas import Alerte, Explication

log = logging.getLogger(__name__)

INTRO = {
    "ok": "Diagnostic : {type}, confiance {conf}.",
    "incertain": "Diagnostic incertain : {type}, confiance {conf}.",
    "sans_trace": "Aucune trace n'est associée à ce bloc.",
    "trace_introuvable": "Trace introuvable après plusieurs essais.",
    "trace_incomplete": "Trace incomplète : diagnostic indisponible.",
    "erreur_modele": "Le diagnostic a échoué (erreur du modèle).",
}


def charger_fiches(fichier=None) -> dict:
    fichier = fichier or chemin("DOSSIER_MODELES") / "fiches.json"
    try:
        with open(fichier, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        log.warning("fiches.json introuvable ou invalide : %s", fichier)
        return {}


def construire_texte(alerte: Alerte, raisons_detection: list,
                     fiches: Optional[dict] = None) -> Explication:
    d = alerte.diagnostic
    if d.statut == statuts.EN_ATTENTE:
        return Explication(etat="en_attente", texte="Diagnostic en attente.",
                           raisons_detection=raisons_detection)
    fiches = fiches or {}
    texte = INTRO.get(d.statut, "Diagnostic indisponible.").format(
        type=d.type or "?", conf=f"{d.confiance:.0%}" if d.confiance is not None else "")
    brut = fiches.get(d.type or "", {})
    verifier = brut.get("verifier", [])
    return Explication(
        etat="prete", texte=texte, raisons_detection=raisons_detection,
        fiche={"sens": brut.get("sens", brut.get("signification", "")),
               "verifier": verifier},
    )


def actualiser_explication(alerte: Alerte, explication_detection: Optional[list] = None,
                           fiches: Optional[dict] = None) -> Explication:
    if explication_detection is None:
        from coeur.explicateur import expliquer_detection
        explication_detection = expliquer_detection(alerte)
    if fiches is None:
        fiches = charger_fiches()
    alerte.explication = construire_texte(alerte, explication_detection, fiches)
    return alerte.explication
