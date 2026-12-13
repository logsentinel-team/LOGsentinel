from datetime import datetime

from commun.schemas import Alerte, EntreeHistorique
from coeur.explicateur import (
    ecarts_aux_medianes, evenements_jamais_vus, expliquer_detection,
)

REFS = {"medianes": {"E1": 2, "E5": 1, "E7": 0}}


def entree(i, couche=1, couleur="rouge", raison="", evts=None, score=0.9):
    return EntreeHistorique(detection_id=f"d-{i}", couche=couche, couleur=couleur,
                            score=score, horodatage=datetime.now(),
                            raison=raison, evenements=evts or [])


def alerte(*entrees):
    return Alerte(alert_id="a-b", block_id="b", couleur="rouge",
                  dernier_score=0.9, historique=list(entrees))


def test_jamais_vus():
    a = alerte(entree(1, raison="evenement_jamais_vu", evts=["E7", "E12"]),
               entree(2, raison="evenement_jamais_vu", evts=["E7"]))
    assert evenements_jamais_vus(a) == ["E7", "E12"]


def test_ecarts_top_et_tri():
    r = ecarts_aux_medianes({"E1": 2, "E5": 9, "E7": 3}, {"E1": 2, "E5": 1, "E7": 0}, top=2)
    assert [e["evenement"] for e in r] == ["E5", "E7"]   # E1 sans écart : exclu


def test_explication_sans_trace_ni_compteurs():
    a = alerte(entree(1, raison="evenement_jamais_vu", evts=["E7"]),
               entree(2, couche=2, score=0.12))
    t = expliquer_detection(a)
    assert "E7" in t and "One-Class SVM" in t


def test_explication_avec_ecarts():
    a = alerte(entree(1, raison="evenement_jamais_vu", evts=["E7"]))
    t = expliquer_detection(a, compteurs={"E5": 9}, references=REFS)
    assert "E5" in t and "au-dessus" in t


def test_deeplog_orange():
    a = alerte(entree(1, couleur="orange", score=0.4))
    assert "DeepLog" in expliquer_detection(a)


def test_aucun_detail_ne_plante():
    assert "pas de détail" in expliquer_detection(alerte())


def test_references_absentes_ou_vides():
    a = alerte(entree(1, raison="evenement_jamais_vu", evts=["E7"]))
    assert "E7" in expliquer_detection(a, compteurs={"E5": 9}, references=None)