"""État cumulé des blocs HDFS en temps du cluster (DT1-01).

Dans cette proposition, les traces distinctes sont conservées par bloc en
ordre d'arrivée. Le seul trace_id d'une ligne multibloc est provisoirement
enregistré pour chacun des blocs cités. Cette association, la portée des
traces entre sessions et la réouverture restent à convenir avec SIM et DT2.
Ajouter une ligne ne déclenche aucune clôture (DT2-01).
"""
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock

from systeme.commun.config import CONFIG
from systeme.commun.formats import EVENEMENTS, Ligne

FENETRE = int(CONFIG["DEEPLOG_FENETRE"])
if FENETRE <= 0:
    raise ValueError("DEEPLOG_FENETRE doit être strictement positive")


def _instant(horodatage: str) -> datetime:
    instant = datetime.fromisoformat(horodatage.replace("Z", "+00:00"))
    if instant.tzinfo is None:
        raise ValueError("L'horodatage du cluster doit préciser son fuseau horaire")
    return instant


@dataclass
class EtatBloc:
    block_id: str
    compteurs: dict[str, int] = field(default_factory=lambda: dict.fromkeys(EVENEMENTS, 0))
    derniere_vue: str = ""
    numero_session: int = 1
    debut_session: str = ""
    lignes_session: int = 0
    trace_ids: list[str] = field(default_factory=list)
    derniers_evenements: list[str] = field(default_factory=list)
    # Contexte de la ligne qui a produit cet instantané, avant le décalage de la fenêtre.
    evenements_precedents: tuple[str, ...] = ()

    def instantane(self) -> "EtatBloc":
        """Isole les collections mutables de l'état que le regroupeur continuera à enrichir."""
        return EtatBloc(
            block_id=self.block_id,
            compteurs=self.compteurs.copy(),
            derniere_vue=self.derniere_vue,
            numero_session=self.numero_session,
            debut_session=self.debut_session,
            lignes_session=self.lignes_session,
            trace_ids=self.trace_ids.copy(),
            derniers_evenements=self.derniers_evenements.copy(),
            evenements_precedents=self.evenements_precedents,
        )


class Regroupeur:
    def __init__(self):
        self._blocs: dict[str, EtatBloc] = {}
        self._verrou = Lock()

    def instantane(self, block_id: str) -> EtatBloc | None:
        """Lit un bloc sans l'ouvrir ni modifier sa session."""
        with self._verrou:
            etat = self._blocs.get(block_id)
            return etat.instantane() if etat is not None else None

    def ajouter_ligne(self, ligne: Ligne) -> list[EtatBloc]:
        """Renvoie un instantané par bloc distinct, dans l'ordre fourni par INF.

        Par choix local, une ligne sans événement reconnu (None) compte pour
        l'activité et les traces, sans alimenter les compteurs ni l'historique.
        Les événements restent en ordre d'arrivée, même si l'heure du cluster
        recule. Seule la date maximale est retenue pour derniere_vue.

        Pour une ligne avec blocs, tout événement hors E1 à E30 et non nul
        lève ValueError avant la première mutation. Le traitement de cette
        erreur dans la boucle du cœur reste à convenir avec INF.
        """
        if not isinstance(ligne.block_ids, list) or any(
            not isinstance(b, str) or not b for b in ligne.block_ids
        ):
            raise ValueError("block_ids doit contenir une liste d'identifiants de blocs")
        if not ligne.block_ids:
            return []
        evenement = ligne.evenement
        if evenement is not None and (not isinstance(evenement, str) or evenement not in EVENEMENTS):
            raise ValueError(f"Événement hors vocabulaire HDFS : {evenement!r}")
        instant = _instant(ligne.horodatage)
        resultats = []
        with self._verrou:
            for block_id in dict.fromkeys(ligne.block_ids):
                etat = self._blocs.get(block_id)
                if etat is None:
                    etat = EtatBloc(block_id, debut_session=ligne.horodatage)
                    self._blocs[block_id] = etat
                if not etat.derniere_vue or instant > _instant(etat.derniere_vue):
                    etat.derniere_vue = ligne.horodatage
                etat.lignes_session += 1
                if ligne.trace_id is not None and ligne.trace_id not in etat.trace_ids:
                    etat.trace_ids.append(ligne.trace_id)

                etat.evenements_precedents = tuple(etat.derniers_evenements)
                if evenement is not None:
                    etat.compteurs[evenement] += 1
                    etat.derniers_evenements.append(evenement)
                    del etat.derniers_evenements[:-FENETRE]
                resultats.append(etat.instantane())
        return resultats

    def blocs_silencieux(self, maintenant, x_secondes=60):
        """Blocs dont la session en cours n'a reçu aucune ligne depuis x_secondes (temps du cluster)."""
        raise NotImplementedError("DT2-01")
