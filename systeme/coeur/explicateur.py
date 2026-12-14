"""Explicateur (ALE-05 à ALE-07) : explication sans modèle génératif.

Références : systeme/modeles/references_explication.json, fiches.json, et SHAP sur xgboost_v3.joblib.
"""


class Explicateur:
    def expliquer_detection(self, alerte, detections):
        raise NotImplementedError("ALE-05")

    def expliquer_diagnostic(self, caracteristiques, diagnostic):
        raise NotImplementedError("ALE-06")

    def texte(self, alerte):
        raise NotImplementedError("ALE-07")
