"""Vérifie que le projet lancé par docker compose marche de bout en bout (INF-07).

À lancer sur le PC (pas dans Docker), une fois « docker compose up -d » fini, depuis la racine du dépôt :
    python systeme/verifier_lancement.py
"""
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx
from opensearchpy import OpenSearch
from systeme.commun.config import chemin, index

NOEUD = "datanode-verif"
BLOC = "blk_-9990000000000000001"
TRACE = "VERIFLANCEMENT01"


def verifier(nom, condition):
    condition = bool(condition)
    print(f"{'OK ' if condition else 'ECHEC'} {nom}")
    return condition


def attendre(condition, delai):
    fin = time.time() + delai
    while time.time() < fin:
        try:
            if condition():
                return True
        except Exception:
            pass
        time.sleep(0.1)
    return False


def main():
    client = OpenSearch("http://localhost:9200")
    ok = True

    # 1. Les 7 index existent (créés par le service init-index)
    noms = [index(n) for n in ("logs", "spans", "traces", "sessions", "detections", "alertes", "noeuds")]
    ok &= verifier("les 7 index existent", all(client.indices.exists(index=n) for n in noms))

    # 2. Le collecteur et l'API répondent
    ok &= verifier("collecteur : GET /sante", attendre(
        lambda: httpx.get("http://localhost:8200/sante").json()["opensearch"] is True, 10))
    ok &= verifier("API : GET /sante", attendre(lambda: httpx.get("http://localhost:8000/sante").status_code == 200, 10))

    # 3. Le critère de la tâche : une ligne écrite dans un dossier de nœud arrive dans logs en moins d'une seconde,
    #    lue par l'adaptateur qui tourne dans le conteneur du cœur
    dossier = chemin("DOSSIER_LOGS") / NOEUD
    dossier.mkdir(parents=True, exist_ok=True)
    ligne = (f"{datetime.now():%y%m%d %H%M%S} 143 INFO dfs.DataNode$DataXceiver: Receiving block {BLOC} "
             f"src: /10.0.0.1:1 dest: /10.0.0.1:2\n")
    debut = time.time()
    with open(dossier / "hdfs-datanode.log", "a", encoding="utf-8", newline="") as f:
        f.write(ligne)

    def trouvee():
        r = client.search(index=index("logs"), body={"query": {"term": {"block_ids": BLOC}}})
        return r["hits"]["hits"][0]["_source"] if r["hits"]["hits"] else None

    arrivee = attendre(lambda: trouvee() is not None, 10)
    latence = time.time() - debut
    ok &= verifier("ligne écrite dans un dossier, retrouvée dans logs", arrivee)
    ok &= verifier(f"en moins d'une seconde ({latence:.2f} s)", arrivee and latence < 1)
    if arrivee:
        doc = trouvee()
        ok &= verifier("avec son événement et son block_id", doc["evenement"] == "E5" and doc["block_ids"] == [BLOC])

    # 4. Un span envoyé au collecteur arrive dans spans
    span = {"trace_id": TRACE, "span_id": TRACE + "S1", "operation": "getFileInfo", "role": "namenode",
            "agent": "Namenode", "machine": "namenode", "debut": "2026-12-19T17:00:00Z"}
    r = httpx.post("http://localhost:8200/spans", json=[span])
    ok &= verifier("span envoyé au collecteur, indexé", r.status_code == 200 and r.json()["indexes"] == 1)

    # Nettoyage : tout ce que la vérification a écrit
    shutil.rmtree(dossier, ignore_errors=True)
    client.delete_by_query(index=index("logs"), body={"query": {"term": {"noeud_id": NOEUD}}}, refresh=True)
    client.delete_by_query(index=index("spans"), body={"query": {"term": {"trace_id": TRACE}}}, refresh=True)
    try:
        client.delete(index=index("noeuds"), id=NOEUD, refresh=True)
    except Exception:
        pass

    print("Lancement validé" if ok else "À corriger")


if __name__ == "__main__":
    main()