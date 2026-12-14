"""Diagnostiqueur (DT2-05 à DT2-07) : type de panne à partir des spans de la trace.

Modèle : systeme/modeles/xgboost_v3.joblib (modèle, colonnes ordonnées, noms des pannes).
Les 90 caractéristiques se calculent avec le même code que hdfs_v3/scripts/preparer_donnees.py.
"""


def trace_complete(spans, maintenant, silence_s=10):
    raise NotImplementedError("DT2-07")


class Diagnostiqueur:
    def __init__(self, dossier_modeles):
        self.dossier_modeles = dossier_modeles

    def caracteristiques(self, spans):
        raise NotImplementedError("DT2-05")

    def diagnostiquer(self, caracteristiques):
        """Renvoie un Diagnostic (type, confiance, deuxième choix)."""
        raise NotImplementedError("DT2-05")
