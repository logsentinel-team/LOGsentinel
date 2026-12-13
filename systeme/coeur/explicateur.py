"""Explicateur (ALE-05 à ALE-07) : explication sans modèle génératif.

Références : systeme/modeles/references_explication.json, fiches.json, et SHAP sur xgboost_v3.joblib.
"""

"""Explicateur : ALE05 (détection), puis ALE06 (diagnostic) et ALE07 (texte final)."""
import json
import logging
from typing import Optional

from commun.config import chemin
from commun.schemas import Alerte

log = logging.getLogger(__name__)

RAISON_JAMAIS_VU = "evenement_jamais_vu"


# ---------------- Chargement ----------------
def charger_references(fichier=None) -> dict:
    """Charge references_explication.json (format à confirmer avec DT)."""
    fichier = fichier or chemin("DOSSIER_MODELES") / "references_explication.json"
    with open(fichier, encoding="utf-8") as f:
        return json.load(f)


def _extraire_medianes(references: Optional[dict]) -> dict[str, float]:
    """Renvoie {"E1": médiane, ...}. SEUL endroit à adapter si le format change."""
    if not references:
        return {}
    brut = references.get("medianes", references)
    return {k: float(v) for k, v in brut.items() if isinstance(v, (int, float))}


# ---------------- Briques ----------------
def evenements_jamais_vus(alerte: Alerte) -> list[str]:
    """Événements signalés comme jamais vus en normal (couche 1, règles)."""
    vus = set()
    for h in alerte.historique:
        if h.raison == RAISON_JAMAIS_VU:
            vus.update(h.evenements)
    return sorted(vus, key=lambda e: int(e[1:]) if e[1:].isdigit() else 0)


def ecarts_aux_medianes(compteurs: dict[str, int], medianes: dict[str, float],
                        top: int = 3) -> list[dict]:
    """Les `top` plus grands écarts entre les compteurs du bloc et la médiane normale."""
    ecarts = []
    for evt, valeur in compteurs.items():
        med = medianes.get(evt, 0.0)
        if valeur != med:
            ecarts.append({"evenement": evt, "valeur": valeur,
                           "mediane": med, "ecart": valeur - med})
    ecarts.sort(key=lambda e: abs(e["ecart"]), reverse=True)
    return ecarts[:top]


# ---------------- ALE05 ----------------
def expliquer_detection(alerte: Alerte, compteurs: Optional[dict[str, int]] = None,
                        references: Optional[dict] = None) -> str:
    """Texte lisible expliquant pourquoi le bloc est signalé, sans aucune trace."""
    phrases: list[str] = []

    # Couche 1 : règles
    jamais_vus = evenements_jamais_vus(alerte)
    if jamais_vus:
        phrases.append("Règles : événement(s) jamais observé(s) dans le trafic normal : "
                       + ", ".join(jamais_vus) + ".")

    # Couche 1 : DeepLog (indice orange)
    if any(h.couche == 1 and h.couleur == "orange" for h in alerte.historique):
        phrases.append("DeepLog : la suite d'événements du bloc s'écarte "
                       "de ce qui est attendu (indice).")

    # Couche 2 : One-Class SVM
    scores2 = [h.score for h in alerte.historique if h.couche == 2]
    if scores2:
        phrases.append(f"One-Class SVM : la session du bloc est jugée anormale "
                       f"(score {scores2[-1]:.2f}).")

    # Écarts aux médianes
    medianes = _extraire_medianes(references)
    if compteurs and medianes:
        for e in ecarts_aux_medianes(compteurs, medianes):
            sens = "au-dessus" if e["ecart"] > 0 else "en dessous"
            phrases.append(f"{e['evenement']} : {e['valeur']} occurrences, "
                           f"{sens} de la médiane normale ({e['mediane']:g}).")

    if not phrases:
        return "Bloc signalé par le système de détection (pas de détail disponible)."
    return "\n".join(phrases)
