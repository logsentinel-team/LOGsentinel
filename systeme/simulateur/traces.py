"""Sous-simulateur de traces (SIM-05).

Pour chaque session anormale, prend une trace anormale de TraceBench du type voulu, lui donne le trace_id
de la session et envoie ses spans au collecteur au fil du temps (docs/contrats.md, partie 4).
"""


def envoyer_spans(spans, url_collecteur):
    raise NotImplementedError("SIM-05")
