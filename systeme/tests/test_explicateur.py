from datetime import datetime, timezone

from commun.schemas import Alerte, EntreeHistorique
from coeur.explicateur import expliquer_detection


def entree(i, source="regle_jamais_vu", couleur="rouge", resume="E7 jamais vu en normal"):
    return EntreeHistorique(detection_id=f"d-{i}", source=source, couleur=couleur,
                            horodatage=datetime.now(timezone.utc), resume=resume)


def alerte(*entrees):
    return Alerte(alerte_id="b", block_id="b", cree_le=datetime.now(timezone.utc),
                  mis_a_jour_le=datetime.now(timezone.utc), couleur="rouge",
                  historique=list(entrees))


def test_raisons_de_detection_sont_structurees():
    raisons = expliquer_detection(alerte(entree(1), entree(2, "ocsvm", resume="Session 3 anormale")))
    assert raisons[0] == {"type": "jamais_vu", "evenement": "E7", "valeur": 1, "habituel": 0}
    assert raisons[1]["type"] == "ocsvm"


def test_raison_regle_maximum_extrait_valeur_et_habituel():
    raison = expliquer_detection(alerte(entree(1, "regle_maximum", resume="E5 dépasse le maximum normal (13/12)")))[0]
    assert raison == {"type": "maximum", "evenement": "E5", "valeur": 13.0, "habituel": 12.0}


def test_raisons_detection_vide_sans_historique():
    assert expliquer_detection(alerte()) == []
