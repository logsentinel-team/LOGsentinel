"""Collecteur de spans (INF-03) : POST /spans sur le port 8200, liste de spans au format du contrat.

Le simulateur envoie les spans de ses traces par petits paquets. Le collecteur vérifie chaque span (champs du
contrat, partie 4), puis les écrit d'un coup dans logsentinel-spans. L'identifiant du document est le span_id :
un span envoyé deux fois remplace le premier au lieu de faire un doublon.
Lancement, depuis la racine du dépôt :  python systeme/adaptateur/collecteur.py
"""
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fastapi import FastAPI, HTTPException
from opensearchpy import OpenSearch
from pydantic import BaseModel
from systeme.commun.config import CONFIG, index


class SpanRecu(BaseModel):
    """Un span tel que le décrit docs/contrats.md, partie 4. Un champ manquant ou du mauvais type donne une erreur 422."""
    trace_id: str
    span_id: str
    parent_id: Optional[str] = None
    operation: str
    role: str
    agent: str
    machine: str
    debut: datetime
    fin: Optional[datetime] = None
    duree_ms: Optional[float] = None
    erreur: Optional[str] = None
    titre_trace: Optional[str] = None


app = FastAPI(title="LOGsentinel, collecteur de spans")
client = OpenSearch(CONFIG["OPENSEARCH_URL"])


def iso(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z" if moment else None


@app.post("/spans")
def recevoir_spans(spans: List[SpanRecu]):
    if not spans:
        return {"recus": 0, "indexes": 0}
    ingere_le = iso(datetime.now(timezone.utc))
    actions = []
    for span in spans:
        doc = span.model_dump()
        doc["debut"], doc["fin"] = iso(span.debut), iso(span.fin)
        doc["ingere_le"] = ingere_le
        actions += [{"index": {"_index": index("spans"), "_id": span.span_id}}, doc]

    try:
        reponse = client.bulk(body=actions)
    except Exception as erreur:
        # OpenSearch absent : on répond 503, le simulateur garde ses spans et réessaie
        raise HTTPException(status_code=503, detail=f"OpenSearch injoignable : {type(erreur).__name__}")

    refuses = []
    for item in reponse["items"]:
        resultat = item["index"]
        if resultat.get("status", 200) >= 300:
            refuses.append({"span_id": resultat.get("_id"), "erreur": resultat.get("error")})
    if refuses:
        print(f"{len(refuses)} span(s) refusé(s) par OpenSearch, premier : {refuses[0]}")
    return {"recus": len(spans), "indexes": len(spans) - len(refuses), "refuses": refuses}


@app.get("/sante")
def sante():
    """Pour Docker et la page Santé du système : le collecteur répond, et OpenSearch ?"""
    try:
        opensearch = client.cluster.health()["status"] != "red"
    except Exception:
        opensearch = False
    return {"collecteur": "ok", "opensearch": opensearch}


def main():
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(CONFIG["PORT_COLLECTEUR"]))


if __name__ == "__main__":
    main()