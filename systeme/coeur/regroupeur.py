"""Regroupeur (DT1-01) : tient en mémoire l'état de chaque bloc ouvert."""
from dataclasses import dataclass, field


@dataclass
class EtatBloc:
    block_id: str
    compteurs: dict = field(default_factory=dict)   # cumulés depuis le début du bloc, jamais remis à zéro
    derniere_vue: str = ""                           # heure du cluster de la dernière ligne
    numero_session: int = 1
    debut_session: str = ""
    lignes_session: int = 0
    trace_ids: list = field(default_factory=list)
    derniers_evenements: list = field(default_factory=list)   # 10 derniers, pour DeepLog


class Regroupeur:
    def ajouter_ligne(self, ligne):
        """Met à jour les blocs cités par la ligne et renvoie leurs états."""
        raise NotImplementedError("DT1-01")

    def blocs_silencieux(self, maintenant, x_secondes=60):
        """Blocs dont la session en cours n'a reçu aucune ligne depuis x_secondes (temps du cluster)."""
        raise NotImplementedError("DT2-01")
