import os

import numpy as np
import pandas as pd
import pytest

xgboost = pytest.importorskip("xgboost")
pytest.importorskip("shap")

from coeur.explicateur import (
    charger_diagnostic, detecter_hesitation, expliquer_diagnostic,
    expliquer_trace, raisons_principales,
)
from coeur.phrases_diagnostic import (
    caracteristiques_sans_phrase, phrase_pour, phrase_raison,
)

CHEMIN_MODELE = "modeles/xgboost_v3.joblib"
CHEMIN_TRACES = "modeles/traces.parquet"
modele_present = pytest.mark.skipif(
    not (os.path.exists(CHEMIN_MODELE) and os.path.exists(CHEMIN_TRACES)),
    reason="vrai modèle ou traces.parquet absent",
)


@pytest.fixture(scope="module")
def petit_modele():
    rng = np.random.default_rng(0)
    X = pd.DataFrame(rng.normal(size=(300, 5)),
                     columns=["duree_totale", "nb_spans", "nb_erreurs", "f4", "f5"])
    y = np.where(X["duree_totale"] > 0.5, 2, np.where(X["nb_erreurs"] > 0, 1, 0))
    m = xgboost.XGBClassifier(n_estimators=30, max_depth=3, random_state=0)
    m.fit(X, y)
    return m, X


# ---------------- Phrases ----------------
def test_phrase_connue_et_repli():
    assert "durée" in phrase_pour("duree_totale_ms", True)
    assert "f4" in phrase_pour("f4", False)          # repli générique


def test_phrase_raison_dit_la_valeur_et_le_sens():
    p = phrase_raison("op_rpc_reportbadblocks", 12.0, True)
    assert "12" in p and "oriente vers" in p
    assert "à l'encontre" in phrase_raison("n_echecs", 0.0, False)


def test_repli_detecte_pour_nom_inconnu():
    assert caracteristiques_sans_phrase(["n_echecs", "f4"]) == ["f4"]


@modele_present
def test_les_90_caracteristiques_ont_une_description():
    import joblib
    cols = joblib.load(CHEMIN_MODELE)["colonnes"]
    assert len(cols) == 90
    assert caracteristiques_sans_phrase(cols) == []


# ---------------- Hésitation ----------------
def test_hesitation_detectee():
    r = detecter_hesitation([0.45, 0.40, 0.15], ["a", "b", "c"], seuil=0.15)
    assert r["hesitant"] and r["second_type"] == "b"


def test_pas_d_hesitation():
    r = detecter_hesitation([0.9, 0.07, 0.03], ["a", "b", "c"], seuil=0.15)
    assert not r["hesitant"] and r["premier_choix"] == "a"


# ---------------- SHAP sur petit modèle ----------------
def test_trois_raisons_triees(petit_modele):
    m, X = petit_modele
    raisons = raisons_principales(m, X.iloc[[0]])
    assert len(raisons) == 3
    impacts = [abs(r["contribution"]) for r in raisons]
    assert impacts == sorted(impacts, reverse=True)
    assert all(r["phrase"] for r in raisons)


def test_expliquer_diagnostic_complet(petit_modele):
    m, X = petit_modele
    r = expliquer_diagnostic(m, X.iloc[[3]])
    assert {"premier_choix", "confiance", "second_type", "second_confiance",
            "hesitant", "raisons_diagnostic", "hesitation"} <= set(r)
    assert 0 <= r["confiance"] <= 1 and len(r["raisons_diagnostic"]) == 3


# ---------------- Vrai modèle ----------------
@modele_present
def test_vrai_modele_sur_10_traces():
    p = charger_diagnostic(CHEMIN_MODELE)
    t = pd.read_parquet(CHEMIN_TRACES)
    for i in range(10):
        r = expliquer_trace(p, t.iloc[[i]])
        assert r["premier_choix"] in p["pannes"]
        assert r["second_type"] in p["pannes"]
        assert len(r["raisons_diagnostic"]) == 3
        assert 0 <= r["confiance"] <= 1
        assert all(x["phrase"] for x in r["raisons_diagnostic"])
