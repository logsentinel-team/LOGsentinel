import asyncio
import logging

from commun.config import CONFIG
from commun.schemas import Alerte, Detection, Diagnostic, EntreeHistorique
from commun import statuts
from coeur.recherche_trace import chercher_trace, COMPLETE
from coeur.textes import actualiser_explication

log = logging.getLogger(__name__)
SEUIL_CONFIANCE_DEFAUT = float(CONFIG["SEUIL_CONFIANCE"])

class Coordinateur:
    """Une alerte par bloc : créée à la première détection, mise à jour ensuite."""

    def __init__(self, stockage, source_spans=None, diagnostiqueur=None,
                 essais=None, delai_s=None, seuil_confiance=None):
        # diagnostiqueur : objet avec diagnostiquer(spans) -> dict
        #   {"type": str, "confiance": float, "deuxieme_choix": str | None}
        self.stockage = stockage
        self.source_spans = source_spans
        self.diagnostiqueur = diagnostiqueur
        self._essais = essais
        self._delai_s = delai_s
        self._seuil = SEUIL_CONFIANCE_DEFAUT if seuil_confiance is None else seuil_confiance
        self._taches: dict[str, asyncio.Task] = {}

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
            raison=det.raison, evenements=det.evenements,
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

        actualiser_explication(alerte)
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
        options = {}
        if self._essais is not None:
            options["essais"] = self._essais
        if self._delai_s is not None:
            options["delai_s"] = self._delai_s

        resultat, spans = await chercher_trace(
            alerte.trace_id, self.source_spans, **options
        )

        diagnostic = None
        if resultat == COMPLETE:
            if self.diagnostiqueur is None:
                statut = statuts.TRACE_TROUVEE
            else:
                try:
                    # Modèle synchrone : hors de la boucle asyncio
                    brut = await asyncio.to_thread(
                        self.diagnostiqueur.diagnostiquer, spans)
                    diagnostic = Diagnostic(
                        type=brut["type"], confiance=brut["confiance"],
                        deuxieme_choix=brut.get("deuxieme_choix"))
                    statut = (statuts.DIAGNOSTIQUEE
                              if diagnostic.confiance >= self._seuil
                              else statuts.INCERTAIN)
                except Exception:
                    log.exception("Erreur du diagnostiqueur pour %s", alert_id)
                    statut = statuts.ERREUR_MODELE
        else:
            # sans_trace, trace_introuvable, trace_incomplete :
            # pas de diagnostic (caractéristiques absentes ou faussées)
            statut = resultat

        alerte = self.stockage.lire(alert_id)  # relire : elle a pu changer
        alerte.statut = statut
        if diagnostic is not None:
            alerte.diagnostic = diagnostic
        actualiser_explication(alerte)
        self.stockage.ecrire(alerte)


