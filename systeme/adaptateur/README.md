# Adaptateur et collecteur (tâche INF)

Fait entrer les données dans le système. Formats : `docs/contrats.md`, parties 3, 4 et 8.

| Fichier | Sous-tâches | Rôle |
|---|---|---|
| `adaptateur.py` | INF-04, INF-06 | suit les dossiers de logs, indexe dans `logs`, met à jour `noeuds`, passe chaque ligne au cœur |
| `analyse.py` | INF-05 | transforme une ligne brute en ligne normalisée (événement, block_ids, trace_id...) |
| `collecteur.py` | INF-03 | `POST /spans` sur le port 8200, écrit dans l'index `spans` |

La tâche INF s'occupe aussi de `systeme/opensearch/`, de `docker-compose.yml` à la racine et de l'intégration finale.
