# Le système LOGsentinel en temps réel

Le code de l'application : simulateur, entrée des données, cœur de détection, API et interface. La recherche et l'entraînement des modèles restent dans `hdfs_v1/` et `hdfs_v3/`.

Avant de coder : lire `docs/contrats.md` (formats communs) et le document « LogSentinel Tâches de réalisation ».

## Qui travaille où

| Dossier | Tâche |
|---|---|
| `commun/` | formats et réglages communs (CTR, déjà prêts) |
| `simulateur/` | SIM |
| `adaptateur/`, `opensearch/`, `docker-compose.yml` | INF |
| `coeur/regroupeur.py`, `coeur/couche1.py` | DT1 |
| `coeur/couche2.py`, `coeur/diagnostiqueur.py` | DT2 |
| `coeur/coordinateur.py`, `coeur/explicateur.py` | ALE |
| `api/`, `interface/` | UI |
| `modeles/` | fichiers des modèles (voir son README) |
| `donnees_simulees/` | logs écrits par le simulateur (hors Git) |

Chacun touche seulement à ses fichiers. Un changement dans `commun/` ou `docs/contrats.md` s'annonce à l'équipe.

## Démarrer

Depuis la racine du dépôt :

```
copy .env.example .env                       (Windows ; cp sous Linux ou Git Bash)
docker compose up -d opensearch dashboards   OpenSearch sur :9200, Dashboards sur :5601
python -m venv .venv
.venv\Scripts\activate                       (Windows ; source .venv/bin/activate sinon)
pip install -r systeme/requirements.txt
pip install torch --index-url https://download.pytorch.org/whl/cpu
python systeme/opensearch/creer_index.py     crée les 7 index
```

Puis télécharger les modèles du Drive dans `systeme/modeles/`. Les autres services du `docker-compose.yml` (profil `systeme`) seront activés par la tâche INF au fur et à mesure.
