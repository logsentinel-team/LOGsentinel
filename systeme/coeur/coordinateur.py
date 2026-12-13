"""Coordinateur (ALE-01 à ALE-04) : une alerte par bloc, recherche de la trace, appel du diagnostic."""


import logging
from commun.schemas import Alerte, Detection, EntreeHistorique

log = logging.getLogger(__name__)


class Coordinateur:
    """Une alerte par bloc : créée à la première détection, mise à jour ensuite."""

    def __init__(self, stockage):
        # stockage : objet avec lire(alert_id) et ecrire(alerte)
        # (OpenSearch en production, dictionnaire en test)
        self.stockage = stockage

    @staticmethod
    def _id_alerte(block_id: str) -> str:
        # L'id est dérivé du bloc : impossible d'avoir deux alertes pour un bloc
        return f"a-{block_id}"

    def traiter_detection(self, det: Detection) -> Alerte:
        alert_id = self._id_alerte(det.block_id)
        alerte = self.stockage.lire(alert_id)

        entree = EntreeHistorique(
            detection_id=det.detection_id, couche=det.couche,
            couleur=det.couleur, score=det.score, horodatage=det.horodatage,
        )

        if alerte is None:
            alerte = Alerte(
                alert_id=alert_id, block_id=det.block_id,
                couleur=det.couleur, dernier_score=det.score,
                historique=[entree], trace_id=det.trace_id,
            )
            log.info("Alerte créée : %s (%s)", alert_id, det.couleur)
        else:
            # Idempotence : détection déjà vue, on ne change rien
            if any(h.detection_id == det.detection_id for h in alerte.historique):
                log.debug("Détection %s déjà traitée", det.detection_id)
                return alerte
            alerte.historique.append(entree)
            alerte.dernier_score = det.score
            # Le rouge l'emporte toujours sur l'orange, jamais l'inverse
            if det.couleur == "rouge":
                alerte.couleur = "rouge"
            if alerte.trace_id is None and det.trace_id:
                alerte.trace_id = det.trace_id
            log.info("Alerte mise à jour : %s", alert_id)

        self.stockage.ecrire(alerte)
        return alerte