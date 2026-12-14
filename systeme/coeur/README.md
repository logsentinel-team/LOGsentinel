# Cœur LOGsentinel (tâches DT1, DT2, ALE)

Un seul programme Python, un fichier par responsable. Échanges entre modules : `docs/contrats.md`, partie 9.

| Fichier | Tâche | Sous-tâches | Rôle |
|---|---|---|---|
| `regroupeur.py` | DT1 | DT1-01 | état de chaque bloc ouvert (compteurs cumulés, dernière vue, session, trace_ids) |
| `couche1.py` | DT1 | DT1-02, DT1-03, DT1-05 | règles (rouge) et DeepLog (orange), à chaque ligne |
| `couche2.py` | DT2 | DT2-01, DT2-02 | fin de session après 60 s, One-Class SVM |
| `diagnostiqueur.py` | DT2 | DT2-05 à DT2-07 | 90 caractéristiques depuis les spans, XGBoost v3 |
| `coordinateur.py` | ALE | ALE-01 à ALE-04 | une alerte par bloc, recherche de la trace, modes dégradés |
| `explicateur.py` | ALE | ALE-05 à ALE-07 | explication des détections et du diagnostic, texte final |
| `main.py` | INF | INF-06, INF-08 | lance le cœur et relie les modules par des files |

Modèles chargés depuis `systeme/modeles/` (voir son README).
