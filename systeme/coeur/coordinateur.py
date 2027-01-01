import asyncio
import logging

from commun.config import CONFIG
from commun.config import index
from commun.schemas import Alerte, Detection, Diagnostic, EntreeHistorique
from commun import statuts
from coeur.recherche_trace import chercher_trace, COMPLETE
from coeur.textes import actualiser_explication

log = logging.getLogger(__name__)
SEUIL_CONFIANCE_DEFAUT = float(CONFIG["SEUIL_CONFIANCE"])


class SourceLogsOpenSearch:
    """Résout le premier trace_id associé au bloc dans l'index des logs."""

    def __init__(self, client):
        self.client = client

    def trace_id_pour_bloc(self, block_id: str):
        reponse = self.client.search(index=index("logs"), body={
            "size": 1,
            "query": {"bool": {"filter": [{"term": {"block_ids": block_id}}],
                                "must": [{"exists": {"field": "trace_id"}}]}},
            "sort": [{"horodatage": {"order": "asc"}}],
            "_source": ["trace_id"],
        })
        hits = reponse.get("hits", {}).get("hits", [])
        return hits[0].get("_source", {}).get("trace_id") if hits else None


def _resume(det: Detection) -> str:
    details = det.details or {}
    evenement = det.evenement or details.get("evenement")
    if det.source == "regle_jamais_vu":
        return f"{evenement or 'Événement'} jamais vu en normal"
    if det.source == "regle_maximum":
        return f"{evenement or 'Événement'} dépasse le maximum normal ({details.get('valeur', '?')}/{details.get('maximum', '?')})"
    if det.source == "deeplog":
        return f"{evenement or 'Séquence'} non prévue par DeepLog"
    if det.source == "ocsvm":
        return f"Session {det.session_numero} anormale"
    return det.source


class Coordinateur:
    """Une alerte par bloc : créée à la première détection, mise à jour ensuite."""

    def __init__(self, stockage, source_spans=None, diagnostiqueur=None,
                 essais=None, delai_s=None, seuil_confiance=None, source_logs=None):
        self.stockage = stockage
        self.source_spans = source_spans
        self.diagnostiqueur = diagnostiqueur
        self.source_logs = source_logs
        self._essais = essais
        self._delai_s = delai_s
        self._seuil = SEUIL_CONFIANCE_DEFAUT if seuil_confiance is None else seuil_confiance
        self._taches: dict[str, asyncio.Task] = {}

    @staticmethod
    def _id_alerte(block_id: str) -> str:
        return block_id

    def traiter_detection(self, det: Detection) -> Alerte:
        alerte_id = self._id_alerte(det.block_id)
        alerte = self.stockage.lire(alerte_id)
        entree = EntreeHistorique(
            detection_id=det.detection_id, horodatage=det.horodatage,
            source=det.source, couleur=det.couleur, resume=_resume(det),
        )
        trace_id = None
        if self.source_logs is not None:
            # Le dépôt de logs renvoie le premier trace_id non nul du bloc.
            try:
                trace_id = self.source_logs.trace_id_pour_bloc(det.block_id)
            except Exception:
                log.exception("Impossible de lire le trace_id du bloc %s", det.block_id)
        if alerte is not None and any(h.detection_id == det.detection_id for h in alerte.historique):
            log.debug("Détection %s déjà traitée", det.detection_id)
            return alerte

        if alerte is None:
            alerte = Alerte(
                alerte_id=alerte_id, block_id=det.block_id,
                cree_le=det.horodatage, mis_a_jour_le=det.horodatage,
                couleur=det.couleur, statut="ouverte", nb_detections=1,
                derniere_detection={"source": det.source, "score": det.score,
                                    "seuil": det.seuil, "session_numero": det.session_numero},
                historique=[entree], trace_id=trace_id,
            )
        else:
            alerte.historique.append(entree)
            alerte.nb_detections += 1
            alerte.mis_a_jour_le = det.horodatage
            alerte.derniere_detection = {
                "source": det.source, "score": det.score, "seuil": det.seuil,
                "session_numero": det.session_numero,
            }
            if det.couleur == "rouge":
                alerte.couleur = "rouge"
            if alerte.trace_id is None and trace_id:
                alerte.trace_id = trace_id

        actualiser_explication(alerte)
        self.stockage.ecrire(alerte)
        return alerte

    def lancer_enrichissement(self, alerte: Alerte) -> None:
        if alerte.couleur != "rouge" or self.source_spans is None:
            return
        tache = self._taches.get(alerte.alerte_id)
        if tache and not tache.done():
            return
        self._taches[alerte.alerte_id] = asyncio.create_task(self._enrichir(alerte.alerte_id))

    async def _enrichir(self, alerte_id: str) -> None:
        alerte = self.stockage.lire(alerte_id)
        options = {}
        if self._essais is not None:
            options["essais"] = self._essais
        if self._delai_s is not None:
            options["delai_s"] = self._delai_s
        resultat, spans = await chercher_trace(alerte.trace_id, self.source_spans, **options)

        diagnostic = Diagnostic(statut=resultat) if resultat != COMPLETE else None
        diag_brut = {}
        if resultat == COMPLETE and self.diagnostiqueur is not None:
            try:
                brut = await asyncio.to_thread(self.diagnostiqueur.diagnostiquer, spans)
                diag_brut = brut
                confiance = float(brut["confiance"])
                diagnostic = Diagnostic(
                    statut=statuts.OK if confiance >= self._seuil else statuts.INCERTAIN,
                    type=brut["type"], confiance=confiance,
                    second_type=brut.get("second_type"),
                    second_confiance=brut.get("second_confiance", brut.get("proba_deuxieme")),
                    modele="xgboost_v3",
                )
            except Exception:
                log.exception("Erreur du diagnostiqueur pour %s", alerte_id)
                diagnostic = Diagnostic(statut=statuts.ERREUR_MODELE)
        elif resultat == COMPLETE:
            # Une trace trouvée sans diagnostiqueur reste en attente.
            diagnostic = Diagnostic(statut=statuts.EN_ATTENTE)

        alerte = self.stockage.lire(alerte_id)
        alerte.diagnostic = diagnostic or Diagnostic(statut=statuts.EN_ATTENTE)
        actualiser_explication(alerte)
        alerte.explication.raisons_diagnostic = diag_brut.get(
            "raisons_diagnostic", diag_brut.get("raisons", []))
        alerte.explication.hesitation = diag_brut.get("hesitation", [])
        self.stockage.ecrire(alerte)
