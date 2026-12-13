import asyncio
import logging

from commun.schemas import Alerte, Detection, EntreeHistorique
from coeur.recherche_trace import chercher_trace, COMPLETE

log = logging.getLogger(__name__)


class Coordinateur:
    """Une alerte par bloc : créée à la première détection, mise à jour ensuite."""

    def __init__(self, stockage, source_spans=None):
        # stockage : objet avec lire(alert_id) et ecrire(alerte)
        # source_spans : objet avec `async chercher(trace_id)` (ALE02)
        self.stockage = stockage
        self.source_spans = source_spans
        self._taches: dict[str, asyncio.Task] = {}  # une tâche max par bloc

    @staticmethod
    def _id_alerte(block_id: str) -> str:
        # L'id est dérivé du bloc : impossible d'avoir deux alertes pour un bloc
        return f"a-{block_id}"

    # ---------------- ALE01 ----------------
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

    # ---------------- ALE02 ----------------
    def lancer_enrichissement(self, alerte: Alerte) -> None:
        """Lance la recherche de trace en arrière-plan (alerte rouge seulement)."""
        if alerte.couleur != "rouge" or self.source_spans is None:
            return
        tache = self._taches.get(alerte.alert_id)
        if tache and not tache.done():
            return  # déjà en cours : pas de doublon
        self._taches[alerte.alert_id] = asyncio.create_task(
            self._enrichir(alerte.alert_id)
        )

    async def _enrichir(self, alert_id: str) -> None:
        alerte = self.stockage.lire(alert_id)
        statut, spans = await chercher_trace(alerte.trace_id, self.source_spans)
        alerte = self.stockage.lire(alert_id)  # relire : elle a pu changer
        alerte.statut = "trace_trouvee" if statut == COMPLETE else statut
        self.stockage.ecrire(alerte)
        # ALE03 : si COMPLETE, appeler le diagnostiqueur ici avec `spans`