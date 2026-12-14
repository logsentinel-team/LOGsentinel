"""Simulateur général (SIM-01, SIM-04, SIM-06, SIM-07).

Une horloge en temps du cluster pilote les deux sous-simulateurs. Voir docs/contrats.md, partie 12.
"""


class Simulateur:
    def __init__(self, vitesse=10, nb_datanodes=3):
        self.vitesse = vitesse
        self.nb_datanodes = nb_datanodes

    def demarrer(self):
        raise NotImplementedError("SIM-01")

    def pause(self):
        raise NotImplementedError("SIM-01")

    def reinitialiser(self):
        raise NotImplementedError("SIM-01")

    def changer_vitesse(self, vitesse):
        raise NotImplementedError("SIM-01")

    def changer_nb_datanodes(self, nombre):
        raise NotImplementedError("SIM-03")

    def injecter(self, type_panne, nombre=1):
        raise NotImplementedError("SIM-06")

    def arreter_noeud(self, noeud_id):
        raise NotImplementedError("SIM-07")
