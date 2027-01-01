"""API LOGsentinel (UI-01 à UI-03), port 8000. Routes : docs/contrats.md, partie 10.

Lancement, depuis la racine du dépôt :  uvicorn systeme.api.main:app --reload --port 8000
"""
import asyncio
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import httpx
from fastapi import FastAPI, HTTPException, Query, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from opensearchpy import OpenSearch
from pydantic import BaseModel

from systeme.api.depot import Depot, lire_date, maintenant
from systeme.api.direct import Direct
from systeme.api.modeles import fiche_modeles, fichiers_modeles
from systeme.commun.config import CONFIG
from systeme.commun.formats import STATUTS_ALERTE

depot = Depot(OpenSearch(CONFIG["OPENSEARCH_URL"]))
direct = Direct(depot)


@asynccontextmanager
async def cycle_de_vie(_app):
    tache = asyncio.create_task(direct.boucle())
    yield
    tache.cancel()


app = FastAPI(title="LOGsentinel", lifespan=cycle_de_vie)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# --- UI-01 : alertes ---
@app.get("/alertes")
def liste_alertes(couleur: Optional[str] = None, statut: Optional[str] = None,
                  type: Optional[str] = None, limite: int = Query(50, ge=1, le=500)):
    """Liste des alertes, la plus récemment mise à jour en premier. statut accepte plusieurs valeurs : ouverte,vue"""
    return depot.alertes(couleur, statut, type, limite)


def _alerte_ou_404(alerte_id):
    alerte = depot.alerte(alerte_id)
    if alerte is None:
        raise HTTPException(status_code=404, detail=f"Alerte {alerte_id} introuvable")
    return alerte


@app.get("/alertes/{alerte_id}")
def une_alerte(alerte_id: str):
    return _alerte_ou_404(alerte_id)


class ChangementStatut(BaseModel):
    statut: str


@app.patch("/alertes/{alerte_id}")
async def changer_statut(alerte_id: str, changement: ChangementStatut):
    if changement.statut not in STATUTS_ALERTE:
        raise HTTPException(status_code=422, detail=f"Statut attendu parmi {', '.join(STATUTS_ALERTE)}")
    _alerte_ou_404(alerte_id)
    alerte = depot.changer_statut(alerte_id, changement.statut)
    await direct.diffuser("alerte", alerte)
    return alerte


@app.get("/alertes/{alerte_id}/logs")
def logs_alerte(alerte_id: str):
    alerte = _alerte_ou_404(alerte_id)
    return depot.marquer_detections(depot.logs_du_bloc(alerte["block_id"]))


@app.get("/alertes/{alerte_id}/trace")
def trace_alerte(alerte_id: str):
    alerte = _alerte_ou_404(alerte_id)
    if not alerte.get("trace_id"):
        return {"trace_id": None, "trace": None, "spans": []}
    return depot.trace(alerte["trace_id"])


# --- UI-01 : nœuds, lignes, chiffres, santé, modèles ---
@app.get("/noeuds")
def noeuds():
    return depot.noeuds()


@app.get("/logs")
def logs(noeud: Optional[str] = None, niveau: Optional[str] = None, apres: Optional[str] = None,
         detections: bool = False, limite: int = Query(100, ge=1, le=500)):
    """Dernières lignes arrivées, les plus récentes en premier, avec la détection qu'elles ont déclenchée."""
    return depot.logs_recents(noeud, niveau, apres, limite, detections)


@app.get("/stats")
def stats():
    return depot.stats()


@app.get("/modeles")
def modeles():
    return fiche_modeles()


async def _sonder(url):
    try:
        async with httpx.AsyncClient(timeout=2) as client:
            reponse = await client.get(url)
        return {"ok": reponse.status_code == 200, "reponse": reponse.json() if reponse.status_code == 200 else None}
    except Exception:
        return {"ok": False, "reponse": None}


@app.get("/sante")
async def sante():
    statut = await asyncio.to_thread(depot.etat_opensearch)
    resultat = {
        "api": "ok",
        "opensearch": {"ok": statut in ("green", "yellow"), "statut": statut},
        "collecteur": await _sonder(f"{CONFIG['URL_COLLECTEUR']}/sante"),
        "simulateur": await _sonder(f"{CONFIG['URL_SIMULATEUR']}/demo/etat"),
        "adaptateur": {"derniere_ligne_le": None, "il_y_a_s": None},
        "chemin": None,
        "modeles": fichiers_modeles(),
        "clients_direct": len(direct.clients),
    }
    if statut:
        derniere = await asyncio.to_thread(depot.derniere_ligne)
        if derniere:
            resultat["adaptateur"] = {"derniere_ligne_le": derniere["ingere_le"],
                                      "il_y_a_s": round((maintenant() - lire_date(derniere["ingere_le"])).total_seconds(), 1)}
        resultat["chemin"] = await asyncio.to_thread(depot.chemin_donnees)
    return resultat


# --- UI-02 : direct ---
@app.websocket("/ws")
async def ws(websocket: WebSocket):
    await direct.accueillir(websocket)
