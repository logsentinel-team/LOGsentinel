"""Couche 2 (DT2-01, DT2-02) : à la fin de chaque session, One-Class SVM sur les compteurs cumulés.

Modèle : systeme/modeles/ocsvm_sessions.joblib (modèle, scaler, colonnes, seuil, X).
"""


class Couche2:
    def __init__(self, dossier_modeles):
        self.dossier_modeles = dossier_modeles

    def noter_session(self, etat_bloc):
        """Renvoie (session, detection ou None)."""
        raise NotImplementedError("DT2-02")
