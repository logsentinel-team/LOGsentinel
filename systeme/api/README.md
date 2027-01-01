# API FastAPI (tâche UI)

Routes et messages WebSocket : `docs/contrats.md`, partie 10. Port 8000, documentation interactive sur `/docs`.

| Fichier | Sous-tâches | Rôle |
|---|---|---|
| `main.py` | UI-01 à UI-03 | routes de l'API |
| `direct.py` | UI-02 | WebSocket `/ws` : envoie ce qui change dans OpenSearch, chaque seconde |
| `depot.py` | UI-01 | toutes les requêtes vers OpenSearch |
| `modeles.py` | UI-01 | fiche des modèles figés, lue dans les fichiers de résultats du dépôt |
| `tests/` | UI-01 à UI-03 | tests avec un faux OpenSearch en mémoire, rempli par `outils/donnees_demo.py` |

Lancer : `uvicorn systeme.api.main:app --reload --port 8000` depuis la racine du dépôt (ou `docker compose up -d api`).

Tester : `python -m pytest systeme/api/tests` depuis la racine du dépôt (pas besoin d'OpenSearch).

Pour voir l'interface avec des données avant que le simulateur et le cœur soient finis :
`python outils/donnees_demo.py` écrit des données au format du contrat, `python outils/donnees_demo.py --effacer` les retire.
