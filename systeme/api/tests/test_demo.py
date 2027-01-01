"""Tests du relais des routes /demo vers le simulateur (UI-03), avec un faux simulateur sur un vrai port."""
import socket
import threading
import time

import pytest
import uvicorn
from fastapi import FastAPI

from systeme.commun.config import CONFIG

appels = []
faux = FastAPI()


@faux.get("/demo/etat")
def etat():
    return {"en_marche": True, "vitesse": 10, "nb_datanodes": 3}


@faux.post("/demo/{action}")
async def action(action: str, corps: dict | None = None):
    appels.append((action, corps))
    if action == "arreter_noeud" and corps["noeud_id"] == "datanode-99":
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Nœud inconnu")
    return {"ok": True, "action": action}


@pytest.fixture(scope="module")
def simulateur():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    serveur = uvicorn.Server(uvicorn.Config(faux, host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=serveur.run, daemon=True).start()
    while not serveur.started:
        time.sleep(0.05)
    ancien = CONFIG["URL_SIMULATEUR"]
    CONFIG["URL_SIMULATEUR"] = f"http://127.0.0.1:{port}"
    yield
    CONFIG["URL_SIMULATEUR"] = ancien
    serveur.should_exit = True


def test_relais_des_commandes(api, simulateur):
    appels.clear()
    assert api.get("/demo/etat").json()["vitesse"] == 10
    for action in ("demarrer", "pause", "reinitialiser"):
        assert api.post(f"/demo/{action}").json()["action"] == action
    api.post("/demo/vitesse", json={"vitesse": 100})
    api.post("/demo/noeuds", json={"nombre": 4})
    api.post("/demo/injecter", json={"type_panne": "Proc_killDN", "nombre": 3})
    api.post("/demo/arreter_noeud", json={"noeud_id": "datanode-02"})
    assert appels == [("demarrer", None), ("pause", None), ("reinitialiser", None),
                      ("vitesse", {"vitesse": 100.0}), ("noeuds", {"nombre": 4}),
                      ("injecter", {"type_panne": "Proc_killDN", "nombre": 3}),
                      ("arreter_noeud", {"noeud_id": "datanode-02"})]


def test_erreurs_verifiees_avant_le_simulateur(api, simulateur):
    appels.clear()
    assert api.post("/demo/injecter", json={"type_panne": "Panne_inventee", "nombre": 1}).status_code == 422
    assert api.post("/demo/vitesse", json={"vitesse": 0}).status_code == 422
    assert api.post("/demo/noeuds", json={"nombre": 0}).status_code == 422
    assert api.post("/demo/voler").status_code == 404
    assert appels == []
    r = api.post("/demo/arreter_noeud", json={"noeud_id": "datanode-99"})
    assert r.status_code == 404 and r.json()["detail"] == "Nœud inconnu"


def test_simulateur_absent(api):
    ancien = CONFIG["URL_SIMULATEUR"]
    CONFIG["URL_SIMULATEUR"] = "http://127.0.0.1:9"
    try:
        r = api.post("/demo/demarrer")
        assert r.status_code == 503 and r.json()["detail"] == "Simulateur injoignable"
    finally:
        CONFIG["URL_SIMULATEUR"] = ancien
