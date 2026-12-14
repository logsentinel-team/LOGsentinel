"""Coordinateur (ALE-01 à ALE-04) : une alerte par bloc, recherche de la trace, appel du diagnostic."""


class Coordinateur:
    def recevoir(self, detection):
        """Crée ou met à jour l'alerte du bloc ; si elle est rouge, lance la recherche de la trace."""
        raise NotImplementedError("ALE-01")
