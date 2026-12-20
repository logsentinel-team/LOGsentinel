
"""API de contrôle du simulateur (SIM-08), port configurable."""

import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Literal

from systeme.commun.config import CONFIG
from systeme.simulateur.simulateur import Simulateur

# Instance partagée du simulateur
sim = Simulateur()

app = FastAPI(
    title="LOGsentinel - API de contrôle du simulateur",
    description="API SIM-08 pour piloter le simulateur HDFS.",
    version="1.0.0",
)


# Modèles des requêtes
class VitesseRequest(BaseModel):
    vitesse: Literal[1, 10, 100]


class NoeudsRequest(BaseModel):
    nombre: int = Field(gt=0)


class InjectionRequest(BaseModel):
    type_panne: str = Field(min_length=1)
    nombre: int = Field(default=1, gt=0)


class ArretNoeudRequest(BaseModel):
    noeud_id: str = Field(min_length=1)


# Gestion des erreurs
def executer_action(action):
    try:
        return action()
    except ValueError as erreur:
        raise HTTPException(status_code=400, detail=str(erreur))
    except RuntimeError as erreur:
        raise HTTPException(status_code=409, detail=str(erreur))


def etat_simulateur():
    return {
        "etat": sim.etat,
        "vitesse": sim.vitesse,
        "nombre_datanodes": sim.nb_datanodes,
        "noeuds_arretes": sorted(sim.noeuds_arretes),
    }


# Routes SIM-08
@app.post("/demo/demarrer")
def demarrer():
    executer_action(sim.demarrer)
    return {
        "message": "Simulateur démarré.",
        **etat_simulateur(),
    }


@app.post("/demo/pause")
def pause():
    executer_action(sim.pause)
    return {
        "message": "Simulateur mis en pause.",
        **etat_simulateur(),
    }


@app.post("/demo/reinitialiser")
def reinitialiser():
    executer_action(sim.reinitialiser)
    return {
        "message": "Simulateur réinitialisé.",
        **etat_simulateur(),
    }


@app.post("/demo/vitesse")
def changer_vitesse(requete: VitesseRequest):
    executer_action(lambda: sim.changer_vitesse(requete.vitesse))
    return {
        "message": "Vitesse modifiée.",
        **etat_simulateur(),
    }


@app.post("/demo/noeuds")
def changer_nombre_noeuds(requete: NoeudsRequest):
    executer_action(lambda: sim.changer_nb_datanodes(requete.nombre))
    return {
        "message": "Nombre de DataNodes modifié.",
        **etat_simulateur(),
    }


@app.post("/demo/injecter")
def injecter_anomalies(requete: InjectionRequest):
    resultat = executer_action(
        lambda: sim.injecter(
            type_panne=requete.type_panne,
            nombre=requete.nombre,
        )
    )
    return {
        "message": "Injection effectuée.",
        "resultat": resultat,
        **etat_simulateur(),
    }


@app.post("/demo/arreter_noeud")
def arreter_noeud(requete: ArretNoeudRequest):
    resultat = executer_action(
        lambda: sim.arreter_noeud(requete.noeud_id)
    )
    return {
        "message": "DataNode arrêté.",
        "resultat": resultat,
        **etat_simulateur(),
    }


# Démarrage du serveur
def main():
    uvicorn.run(app, host="0.0.0.0", port=int(CONFIG["PORT_SIMULATEUR"]))


if __name__ == "__main__":
    main()
