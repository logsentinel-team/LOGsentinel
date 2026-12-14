"""Couche 1 (DT1-02, DT1-03, DT1-05) : à chaque ligne, règles puis DeepLog.

Modèles : systeme/modeles/regles_couche1.json, deeplog.pt et deeplog.json (fenêtre 10, top_k 5).
"""


class Couche1:
    def __init__(self, dossier_modeles):
        self.dossier_modeles = dossier_modeles

    def verifier(self, ligne, etat_bloc):
        """Renvoie la liste des détections (rouge pour une règle, orange pour DeepLog)."""
        raise NotImplementedError("DT1-02, DT1-03")
