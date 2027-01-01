class FauxDiagnostiqueur:
    """Remplace le vrai diagnostiqueur (DT2) dans les tests."""

    def __init__(self, resultat=None, erreur=None):
        self.resultat = resultat or {
            "type": "panne_datanode", "confiance": 0.92,
            "deuxieme_choix": "panne_reseau",
        }
        self.erreur = erreur
        self.appels = 0

    def diagnostiquer(self, spans):
        self.appels += 1
        if self.erreur:
            raise self.erreur
        return self.resultat