"""Sous-simulateur de logs (SIM-02, SIM-03).

Rejoue les lignes de test de HDFS.log : heure remplacée par l'heure simulée, trace_id ajouté en fin de ligne,
une ligne écrite dans le fichier du nœud qui correspond (docs/contrats.md, partie 3).
"""


def noeud_de_la_ligne(ligne, nb_datanodes):
    """Renvoie le dossier du nœud (namenode ou datanode-XX) qui écrit cette ligne."""
    raise NotImplementedError("SIM-03")


def ecrire_ligne(ligne, dossier_logs):
    raise NotImplementedError("SIM-02")
