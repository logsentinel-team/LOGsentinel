"""Tests de l'API (UI-01) avec un faux OpenSearch rempli par outils/donnees_demo.py."""
from systeme.commun.formats import STATUTS_ALERTE


def test_liste_des_alertes_triee_par_mise_a_jour(api, donnees):
    alertes = api.get("/alertes").json()
    assert len(alertes) == len(donnees["alertes"])
    dates = [a["mis_a_jour_le"] for a in alertes]
    assert dates == sorted(dates, reverse=True)


def test_filtres_des_alertes(api):
    rouges = api.get("/alertes", params={"couleur": "rouge"}).json()
    assert rouges and all(a["couleur"] == "rouge" for a in rouges)
    ouvertes = api.get("/alertes", params={"statut": "ouverte,vue"}).json()
    assert ouvertes and all(a["statut"] in ("ouverte", "vue") for a in ouvertes)
    kill = api.get("/alertes", params={"type": "Proc_killDN"}).json()
    assert [a["diagnostic"]["type"] for a in kill] == ["Proc_killDN"]
    assert len(api.get("/alertes", params={"limite": 2}).json()) == 2


def test_une_alerte_et_404(api):
    alerte = api.get("/alertes/blk_-7217309400305256285").json()
    assert alerte["diagnostic"]["type"] == "Proc_killDN"
    assert api.get("/alertes/blk_inconnu").status_code == 404


def test_changer_le_statut(api):
    r = api.patch("/alertes/blk_-7217309400305256285", json={"statut": "vue"})
    assert r.status_code == 200 and r.json()["statut"] == "vue"
    assert api.get("/alertes/blk_-7217309400305256285").json()["statut"] == "vue"
    assert api.patch("/alertes/blk_-7217309400305256285", json={"statut": "fermee"}).status_code == 422
    assert api.patch("/alertes/blk_inconnu", json={"statut": "vue"}).status_code == 404
    assert set(STATUTS_ALERTE) == {"ouverte", "vue", "resolue"}


def test_lignes_du_bloc_avec_detection(api):
    lignes = api.get("/alertes/blk_-7217309400305256285/logs").json()
    assert lignes and all("blk_-7217309400305256285" in l["block_ids"] for l in lignes)
    assert [l["horodatage"] for l in lignes] == sorted(l["horodatage"] for l in lignes)
    marquees = [l for l in lignes if l.get("detection")]
    assert marquees and marquees[0]["evenement"] == "E7"
    assert marquees[0]["detection"]["resume"] == "Règle : E7 jamais vu"


def test_trace_liee(api):
    t = api.get("/alertes/blk_-7217309400305256285/trace").json()
    assert t["trace"]["nb_spans"] == len(t["spans"]) == 12
    assert t["spans"][0]["parent_id"] is None
    assert any(s["erreur"] == "connection refused" for s in t["spans"])
    # sans trace_id dans les lignes : réponse vide, pas d'erreur
    vide = api.get("/alertes/blk_6619038271145920088/trace").json()
    assert vide == {"trace_id": None, "trace": None, "spans": []}
    # trace_id connu mais trace jamais reçue
    introuvable = api.get("/alertes/blk_4821190387712266034/trace").json()
    assert introuvable["trace"] is None and introuvable["spans"] == []


def test_noeuds_avec_debit_et_activite(api):
    noeuds = {n["noeud_id"]: n for n in api.get("/noeuds").json()}
    assert set(noeuds) == {"namenode", "datanode-01", "datanode-02", "datanode-03"}
    assert noeuds["datanode-03"]["etat"] == "silencieux"
    assert noeuds["datanode-03"]["lignes_par_seconde"] == 0
    assert len(noeuds["namenode"]["activite"]) in (20, 21)
    assert noeuds["namenode"]["lignes_par_seconde"] > 0


def test_lignes_recentes(api):
    lignes = api.get("/logs", params={"limite": 30}).json()
    assert len(lignes) == 30
    assert [l["ingere_le"] for l in lignes] == sorted((l["ingere_le"] for l in lignes), reverse=True)
    dn1 = api.get("/logs", params={"noeud": "datanode-01"}).json()
    assert dn1 and all(l["noeud_id"] == "datanode-01" for l in dn1)
    seules = api.get("/logs", params={"detections": True}).json()
    assert seules and all(l.get("detection") for l in seules)
    apres = api.get("/logs", params={"apres": lignes[5]["ingere_le"]}).json()
    assert len(apres) == 5


def test_stats(api, donnees):
    s = api.get("/stats").json()
    alertes = [d for _, d in donnees["alertes"]]
    assert s["alertes_rouges"] == sum(1 for a in alertes if a["couleur"] == "rouge" and a["statut"] != "resolue")
    assert s["alertes_orange"] == sum(1 for a in alertes if a["couleur"] == "orange" and a["statut"] != "resolue")
    assert s["alertes_resolues"] == 2
    assert s["noeuds_total"] == 4 and s["noeuds_actifs"] == 3 and s["datanodes_total"] == 3
    assert s["sessions_notees"] == len(donnees["sessions"])
    assert len(s["debit"]) in (20, 21) and s["lignes_par_seconde"] > 0
    assert len(s["detections_par_minute"]) == 13
    total = sum(m["deeplog"] + m["regles"] + m["ocsvm"] for m in s["detections_par_minute"])
    assert 0 < total <= len(donnees["detections"])
    types = {t["type"]: t["nombre"] for t in s["types_panne"]}
    assert types["Proc_killDN"] == 1 and "Sys_deadDN" not in types   # incertain : pas compté


def test_modeles(api):
    m = api.get("/modeles").json()
    noms = [x["nom"] for x in m["modeles"]]
    assert noms == ["Règles", "DeepLog", "One-Class SVM", "XGBoost v3"]
    assert m["modeles"][2]["test"]["f1"] == 0.9969
    assert any(x["x"] == "60" for x in m["choix_x"])


def test_sante(api, client_os):
    s = api.get("/sante").json()
    assert s["api"] == "ok" and s["opensearch"]["ok"]
    assert s["chemin"]["lignes"] > 0 and s["chemin"]["alertes"] == 11
    assert s["adaptateur"]["il_y_a_s"] is not None
    assert s["simulateur"]["ok"] is False        # pas de simulateur pendant les tests
    client_os.en_panne = True
    s = api.get("/sante").json()
    assert s["opensearch"] == {"ok": False, "statut": None} and s["chemin"] is None
