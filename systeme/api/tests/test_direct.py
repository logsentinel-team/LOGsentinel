"""Tests du WebSocket /ws (UI-02)."""
from datetime import datetime, timedelta, timezone

from systeme.commun.config import index


def recevoir_jusqua(ws, condition, maximum=40):
    vus = []
    for _ in range(maximum):
        message = ws.receive_json()
        vus.append(message)
        if condition(message, vus):
            return vus
    raise AssertionError(f"message attendu jamais reçu, reçus : {[m['type'] for m in vus]}")


def test_stats_et_noeuds_envoyes_regulierement(api):
    with api.websocket_connect("/ws") as ws:
        vus = recevoir_jusqua(ws, lambda m, v: {"stats", "noeuds"} <= {x["type"] for x in v})
        stats = next(m for m in vus if m["type"] == "stats")["donnees"]
        assert "alertes_rouges" in stats and "debit" in stats
        noeuds = next(m for m in vus if m["type"] == "noeuds")["donnees"]
        assert len(noeuds) == 4
        # L'historique n'est pas renvoyé à la connexion
        assert not any(m["type"] in ("alerte", "detection") for m in vus)


def test_alerte_modifiee_diffusee(api):
    with api.websocket_connect("/ws") as ws:
        recevoir_jusqua(ws, lambda m, v: m["type"] == "stats")
        api.patch("/alertes/blk_5121090087731664120", json={"statut": "resolue"})
        vus = recevoir_jusqua(ws, lambda m, v: m["type"] == "alerte")
        alerte = vus[-1]["donnees"]
        assert alerte["alerte_id"] == "blk_5121090087731664120" and alerte["statut"] == "resolue"


def test_nouvelle_alerte_detection_et_lignes(api, client_os, donnees):
    with api.websocket_connect("/ws") as ws:
        recevoir_jusqua(ws, lambda m, v: m["type"] == "stats")
        # Le cœur écrit une nouvelle détection, une alerte plus récente et une ligne
        derniere = max(d["mis_a_jour_le"] for _, d in donnees["alertes"])
        plus_tard = datetime.fromisoformat(derniere.replace("Z", "+00:00")) + timedelta(seconds=5)
        moment = plus_tard.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        alerte = dict(donnees["alertes"][0][1], alerte_id="blk_111", block_id="blk_111", mis_a_jour_le=moment,
                      cree_le=moment)
        client_os.index(index("alertes"), alerte, "blk_111")
        client_os.index(index("detections"), {"detection_id": "nouvelle", "horodatage": moment, "block_id": "blk_111",
                                              "session_numero": 1, "source": "regle_jamais_vu", "couleur": "rouge",
                                              "evenement": "E7", "score": None, "seuil": None, "details": {}}, "nouvelle")
        ligne = dict(donnees["logs"][0][1], block_ids=["blk_111"],
                     ingere_le=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z")
        client_os.index(index("logs"), ligne)
        vus = recevoir_jusqua(ws, lambda m, v: {"alerte", "detection", "lignes"} <= {x["type"] for x in v})
        assert next(m for m in vus if m["type"] == "alerte")["donnees"]["alerte_id"] == "blk_111"
        assert next(m for m in vus if m["type"] == "detection")["donnees"]["detection_id"] == "nouvelle"
        lignes = next(m for m in vus if m["type"] == "lignes")["donnees"]
        assert lignes[0]["block_ids"] == ["blk_111"]
