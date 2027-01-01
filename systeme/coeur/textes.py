"""ALE07 : assemblage du texte final selon le statut."""
import json
import logging
from typing import Optional

from commun import statuts
from commun.config import chemin
from commun.schemas import Alerte

log = logging.getLogger(__name__)

TEXTE_EN_ATTENTE = "explication en attente"

# Une phrase d'introduction par statut
INTRO = {
    statuts.DIAGNOSTIQUEE: "Panne diagnostiquée : {type} (confiance {conf}).",
    statuts.INCERTAIN: ("Diagnostic incertain : {type} (confiance faible, {conf}). "
                        "À vérifier manuellement."),
    statuts.SANS_TRACE: "Aucune trace n'est associée à ce bloc : pas de diagnostic possible.",
    statuts.TRACE_INTROUVABLE: "Trace introuvable après plusieurs essais : pas de diagnostic.",
    statuts.TRACE_INCOMPLETE: ("Trace incomplète : le diagnostic aurait été faussé, "
                               "il n'a pas été tenté."),
    statuts.ERREUR_MODELE: "Le diagnostic a échoué (erreur du modèle).",
    statuts.TRACE_TROUVEE: "Trace trouvée, diagnostic non disponible.",
}


def charger_fiches(fichier=None) -> dict:
    """Charge fiches.json ; dictionnaire vide si absent (jamais d'exception)."""
    fichier = fichier or chemin("DOSSIER_MODELES") / "fiches.json"
    try:
        with open(fichier, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        log.warning("fiches.json introuvable ou invalide : %s", fichier)
        return {}


def _fiche_pour(type_panne: str, fiches: dict) -> Optional[dict]:
    """SEUL endroit à adapter si le format de fiches.json change."""
    return fiches.get(type_panne)


def _texte_fiche(type_panne: str, fiches: dict) -> str:
    fiche = _fiche_pour(type_panne, fiches)
    if not fiche:
        return ""
    sens = fiche.get("sens", fiche.get("signification", ""))
    lignes = [f"Fiche {type_panne} : {sens}"]
    verifications = fiche.get("verifier", [])
    if isinstance(verifications, str):
        verifications = [verifications]
    for v in verifications:
        lignes.append(f"  - À vérifier : {v}")
    return "\n".join(lignes)


def construire_texte(alerte: Alerte, explication_detection: str,
                     fiches: Optional[dict] = None) -> str:
    """Texte final de l'alerte, selon son statut."""
    fiches = fiches or {}
    if alerte.statut == statuts.EN_ATTENTE:
        return TEXTE_EN_ATTENTE

    d = alerte.diagnostic
    modele = INTRO.get(alerte.statut, "Alerte en cours de traitement.")
    intro = modele.format(type=d.type if d else "?",
                          conf=f"{d.confiance:.0%}" if d else "")
    blocs = [intro]

    if d is not None:
        if d.raisons:
            blocs.append("Raisons principales :\n" + "\n".join(f"  - {r}" for r in d.raisons))
        if d.hesitant and d.deuxieme_choix:
            blocs.append(f"Hésitation : cela pourrait aussi être {d.deuxieme_choix}.")
        fiche = _texte_fiche(d.type, fiches)
        if fiche:
            blocs.append(fiche)

    # Filet de sécurité : explication des couches 1 et 2, toujours présente
    blocs.append("Pourquoi le bloc a été signalé :\n" + explication_detection)
    return "\n\n".join(blocs)


def actualiser_explication(alerte: Alerte, explication_detection: Optional[str] = None,
                           fiches: Optional[dict] = None) -> str:
    """Écrit le texte ALE07 dans l'alerte, ou conserve l'état d'attente."""
    if alerte.statut == statuts.EN_ATTENTE:
        alerte.explication = TEXTE_EN_ATTENTE
        return alerte.explication

    if explication_detection is None:
        from coeur.explicateur import expliquer_detection
        explication_detection = expliquer_detection(alerte)
    if fiches is None:
        fiches = charger_fiches()

    alerte.explication = construire_texte(alerte, explication_detection, fiches)
    return alerte.explication