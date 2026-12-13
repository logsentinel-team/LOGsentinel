from datetime import datetime
from commun.schemas import Detection
from coeur.coordinateur import Coordinateur
from tests.stockage import StockageMemoire


def det(i, couleur="orange", bloc="blk_1", score=0.5):
    return Detection(detection_id=f"d-{i}", block_id=bloc, couche=1,
                     couleur=couleur, score=score, horodatage=datetime.now())


def test_premiere_detection_cree_alerte():
    c = Coordinateur(StockageMemoire())
    a = c.traiter_detection(det(1))
    assert a.alert_id == "a-blk_1" and len(a.historique) == 1


def test_seconde_detection_met_a_jour():
    c = Coordinateur(StockageMemoire())
    c.traiter_detection(det(1, "orange", score=0.4))
    a = c.traiter_detection(det(2, "rouge", score=0.9))
    assert len(a.historique) == 2
    assert a.couleur == "rouge" and a.dernier_score == 0.9


def test_rouge_ne_redevient_pas_orange():
    c = Coordinateur(StockageMemoire())
    c.traiter_detection(det(1, "rouge"))
    a = c.traiter_detection(det(2, "orange"))
    assert a.couleur == "rouge"


def test_idempotence():
    c = Coordinateur(StockageMemoire())
    for _ in range(3):
        a = c.traiter_detection(det(1))
    assert len(a.historique) == 1
    