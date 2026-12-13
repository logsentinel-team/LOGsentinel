"""Explicateur (ALE-05 à ALE-07) : explication sans modèle génératif.

Références : systeme/modeles/references_explication.json, fiches.json, et SHAP sur xgboost_v3.joblib.
"""

"""Explicateur : ALE05 (détection), puis ALE06 (diagnostic) et ALE07 (texte final)."""
import json
import logging
from typing import Optional

from commun.config import chemin
from commun.schemas import Alerte

import numpy as np
from coeur.phrases_diagnostic import phrase_pour

from coeur.phrases_diagnostic import phrase_raison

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


# ---------------- ALE06 ----------------
def _valeurs_shap(explainer, X, indice_classe: int) -> np.ndarray:
    """SEUL endroit à adapter selon la version de shap.

    Selon la version, shap_values renvoie : une liste (une matrice par classe),
    ou un tableau (n, features, classes), ou (n, features) pour du binaire.
    On renvoie le vecteur (features,) de la classe demandée pour la 1re ligne.
    """
    sv = explainer.shap_values(X)
    if isinstance(sv, list):
        return np.asarray(sv[indice_classe])[0]
    sv = np.asarray(sv)
    if sv.ndim == 3:
        return sv[0, :, indice_classe]
    return sv[0]


def raisons_principales(modele, X, explainer=None, top: int = 3) -> list[dict]:
    """Les `top` caractéristiques qui ont le plus pesé dans la classe prédite.

    X : DataFrame d'UNE ligne, colonnes dans l'ordre du modèle.
    """
    import shap  # import local : shap est lent à charger
    explainer = explainer or shap.TreeExplainer(modele)
    probas = modele.predict_proba(X)[0]
    indice = int(np.argmax(probas))
    shap_vals = _valeurs_shap(explainer, X, indice)

    ordre = np.argsort(-np.abs(shap_vals))[:top]
    raisons = []
    for i in ordre:
        nom = X.columns[i]
        impact = float(shap_vals[i])
        raisons.append({
            "caracteristique": nom,
            "valeur": float(X.iloc[0, i]),
            "impact": impact,
            # impact > 0 : cette valeur pousse VERS la classe prédite
            "pousse_vers_le_type": impact > 0,
            "phrase": phrase_raison(nom, float(X.iloc[0, i]), impact > 0),
        })
    return raisons


def detecter_hesitation(probas, classes, seuil: float = 0.15) -> dict:
    """Hésitation si le 1er et le 2e choix sont proches."""
    probas = np.asarray(probas, dtype=float)
    ordre = np.argsort(-probas)
    p1, p2 = float(probas[ordre[0]]), float(probas[ordre[1]])
    return {
        "premier_choix": str(classes[ordre[0]]), "confiance": p1,
        "deuxieme_choix": str(classes[ordre[1]]), "proba_deuxieme": p2,
        "hesitant": (p1 - p2) < seuil,
    }


def expliquer_diagnostic(modele, X, seuil_hesitation: float = 0.15,
                         explainer=None, top: int = 3) -> dict:
    """ALE06 : type, confiance, 3 raisons, hésitation. X = DataFrame d'une ligne."""
    probas = modele.predict_proba(X)[0]
    hes = detecter_hesitation(probas, modele.classes_, seuil_hesitation)
    hes["raisons"] = raisons_principales(modele, X, explainer, top)
    return hes

# ---------------- Chargement du paquet XGBoost ----------------
def charger_diagnostic(fichier=None) -> dict:
    """Ouvre xgboost_v3.joblib : {'modele', 'colonnes', 'pannes', ...}."""
    import joblib
    fichier = fichier or chemin("DOSSIER_MODELES") / "xgboost_v3.joblib"
    return joblib.load(fichier)


def expliquer_trace(paquet: dict, X, seuil_hesitation: float = 0.15,
                    explainer=None, top: int = 3) -> dict:
    """Comme expliquer_diagnostic, avec les vrais noms de types de panne.

    X : DataFrame d'une ligne ; les colonnes sont remises dans l'ordre du modèle.
    """
    X = X[paquet["colonnes"]]
    r = expliquer_diagnostic(paquet["modele"], X, seuil_hesitation, explainer, top)
    pannes = paquet["pannes"]

    def nom(c):
        # classes_ numériques (0..10) -> nom de panne ; sinon déjà un nom
        try:
            return pannes[int(c)]
        except (ValueError, TypeError, IndexError):
            return str(c)

    r["premier_choix"] = nom(r["premier_choix"])
    r["deuxieme_choix"] = nom(r["deuxieme_choix"])
    return r
