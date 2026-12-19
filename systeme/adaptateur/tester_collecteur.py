"""Teste le collecteur de spans (INF-03) avec le vrai OpenSearch, sans lancer le serveur :
TestClient de FastAPI envoie les requêtes directement à l'application.

Il faut OpenSearch lancé et les index créés. Utilisation, depuis la racine du dépôt :
    python systeme/adaptateur/tester_collecteur.py
"""
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", message=".*httpx.*")   # simple avertissement de la bibliothèque de test
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fastapi.testclient import TestClient
from systeme.adaptateur import collecteur
from systeme.commun.config import index

TRACE = "TEST0000TRACE001"


def span(numero, parent=None, **autres):
    s = {
        "trace_id": TRACE, "span_id": f"TESTSPAN{numero:08d}", "parent_id": parent,
        "operation": "getFileInfo", "role": "namenode", "agent": "Namenode", "machine": "namenode",
        "debut": "2026-12-09T14:32:05.120Z", "fin": "2026-12-09T14:32:05.121Z",
        "duree_ms": 0.75, "erreur": None, "titre_trace": "fs -copyToLocal",
    }
    s.update(autres)
    return s


def verifier(nom, condition):
    condition = bool(condition)   # « a and b » renvoie b lui-même : on veut un vrai True ou False
    print(f"{'OK ' if condition else 'ECHEC'} {nom}")
    return condition


def compter(client):
    client.indices.refresh(index=index("spans"))
    return client.count(index=index("spans"), body={"query": {"term": {"trace_id": TRACE}}})["count"]


def nettoyer(client):
    client.delete_by_query(index=index("spans"), body={"query": {"term": {"trace_id": TRACE}}}, refresh=True)


class OpenSearchEnPanne:
    def bulk(self, body):
        raise ConnectionError("OpenSearch arrêté")


def main():
    os_client = collecteur.client
    nettoyer(os_client)
    http = TestClient(collecteur.app)
    ok = True

    # 1. Une trace de deux spans (racine + enfant, l'enfant en erreur) est écrite
    racine = span(1, fin=None, duree_ms=None)                  # racine pas encore terminée
    enfant = span(2, parent="TESTSPAN00000001", erreur="connection refused")
    r = http.post("/spans", json=[racine, enfant])
    ok &= verifier("POST /spans répond 200, 2 indexés", r.status_code == 200 and r.json()["indexes"] == 2)
    doc = os_client.get(index=index("spans"), id="TESTSPAN00000002")["_source"]
    ok &= verifier("span relu avec ses champs et ingere_le",
                   doc["parent_id"] == "TESTSPAN00000001" and doc["erreur"] == "connection refused"
                   and doc["debut"] == "2026-12-09T14:32:05.120Z" and doc["ingere_le"])
    doc = os_client.get(index=index("spans"), id="TESTSPAN00000001")["_source"]
    ok &= verifier("racine sans fin acceptée", doc["parent_id"] is None and doc["fin"] is None)

    # 2. Le même span renvoyé (fin de la racine) remplace l'ancien : pas de doublon
    r = http.post("/spans", json=[span(1)])
    doc = os_client.get(index=index("spans"), id="TESTSPAN00000001")["_source"]
    ok &= verifier("renvoi du même span : remplacé, pas doublé",
                   r.status_code == 200 and compter(os_client) == 2 and doc["fin"] is not None)

    # 3. Un span mal formé est refusé avec une erreur claire, et rien n'est écrit
    r = http.post("/spans", json=[{"span_id": "TESTSPAN99999999", "trace_id": TRACE}])
    ok &= verifier("span incomplet refusé (422)", r.status_code == 422 and compter(os_client) == 2)
    r = http.post("/spans", json=[span(3, debut="pas une date")])
    ok &= verifier("date invalide refusée (422)", r.status_code == 422 and compter(os_client) == 2)

    # 4. Un gros paquet de 2 000 spans d'un coup
    debut = time.time()
    r = http.post("/spans", json=[span(i, parent="TESTSPAN00000001") for i in range(10, 2010)])
    ok &= verifier(f"2 000 spans en une requête ({time.time() - debut:.2f} s)",
                   r.status_code == 200 and r.json()["indexes"] == 2000 and compter(os_client) == 2002)

    # 5. Santé
    r = http.get("/sante")
    ok &= verifier("GET /sante : collecteur et OpenSearch ok", r.json() == {"collecteur": "ok", "opensearch": True})

    # 6. OpenSearch arrêté : réponse 503, le simulateur saura qu'il doit réessayer
    collecteur.client = OpenSearchEnPanne()
    r = http.post("/spans", json=[span(5000)])
    ok &= verifier("OpenSearch absent : 503", r.status_code == 503)
    collecteur.client = os_client

    nettoyer(os_client)
    print("Collecteur validé" if ok else "À corriger")


if __name__ == "__main__":
    main()