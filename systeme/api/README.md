# API FastAPI (tâche UI)

Routes et messages WebSocket : `docs/contrats.md`, partie 10. Port 8000.

| Sous-tâches | Rôle |
|---|---|
| UI-01 | routes `/alertes`, `/noeuds`, `/stats`, `/sante` |
| UI-02 | WebSocket `/ws` |
| UI-03 | relais des routes `/demo/...` vers le simulateur (port 8100) |

Lancer : `uvicorn systeme.api.main:app --reload --port 8000` depuis la racine du dépôt.
