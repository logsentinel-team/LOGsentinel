"""API LOGsentinel (UI-01 à UI-03). Routes : docs/contrats.md, partie 10."""
from fastapi import FastAPI

app = FastAPI(title="LOGsentinel")


@app.get("/sante")
def sante():
    return {"api": "ok"}
