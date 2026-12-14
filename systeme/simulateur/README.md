# Simulateur (tâche SIM)

Rejoue les vraies données de test comme un cluster vivant. Formats : `docs/contrats.md`, parties 2, 3, 4, 10 et 12.

| Fichier | Sous-tâches | Rôle |
|---|---|---|
| `simulateur.py` | SIM-01, SIM-04, SIM-06, SIM-07 | horloge commune, scénario, lien bloc et trace, injection, arrêt d'un nœud |
| `logs.py` | SIM-02, SIM-03 | écrit les lignes dans `systeme/donnees_simulees/logs/<noeud>/` |
| `traces.py` | SIM-05 | envoie les spans au collecteur (`POST :8200/spans`) |
| `controle.py` | SIM-08 | routes `/demo/...` sur le port 8100 |

Entrées : `data/HDFS_v1.zip`, `data/HDFS_v3_TraceBench.zip`, `hdfs_v1/data/counts.parquet`.
Sorties : fichiers de logs qui grossissent, spans envoyés au collecteur.

Lancer : `python -m systeme.simulateur.controle` depuis la racine du dépôt.
