# Étape 2 — Rida : Réseau de neurones sur graphe (GNN)

## Présentation

Une trace HDFS est naturellement un arbre d'appels : le client appelle le NameNode, qui appelle les DataNodes,
qui s'appellent entre eux. Les modèles classiques (Random Forest, XGBoost) résument cette structure en 90
caractéristiques agrégées et perdent l'information topologique.

Un GNN lit directement la structure du graphe : il propage des messages entre nœuds voisins, ce qui lui permet
de détecter où dans l'arbre l'erreur se produit, sur quel type de machine, et comment elle se propage.
C'est particulièrement pertinent pour distinguer des pannes comme `Sys_deadDN` (machine arrêtée) et
`Sys_panicDN` (machine en panique), qui produisent des erreurs similaires mais à des endroits différents
dans l'arbre d'appels.

## Données

| Fichier | Rôle |
|---|---|
| `etapes.parquet` | Une ligne par trace : listes `ops`, `agents`, `roles`, `machines`, `durees_ms`, `erreurs` — chaque étape devient un nœud |
| `aretes.parquet` | Une ligne par arête : `src`, `dst`, `type` (0=appel, 1=suite dans le même fil) |
| `traces.parquet` | Utilisé uniquement pour les `trace_id`, `label` et `split` |

## Architecture

```
Étapes (nœuds)
    │
    ▼
Embeddings : op (16d) + agent (4d) + role (4d) + erreur (16d) + durée log1p normalisée (1d)
    │                                                                    = 41 dimensions
    ▼
SAGEConv(41 → hidden) + ReLU + Dropout
    │
    ▼
SAGEConv(hidden → hidden) + ReLU + Dropout
    │
    ▼
Global Mean Pooling  (agrège tous les nœuds du graphe)
    │
    ▼
Linear(hidden → 11)  →  11 types de panne
```

Choix de GraphSAGE (SAGEConv) plutôt que GCN : plus robuste aux graphes de tailles très variables
(7 à 420 nœuds), pas de normalisation par degré qui pénalise les nœuds très connectés.

## Prétraitement

Chaque trace est convertie en `torch_geometric.data.Data` :

- **Nœuds** : chaque étape de `etapes.parquet` devient un nœud. Les variables catégorielles
  (`ops`, `agents`, `roles`, `erreurs`) sont stockées comme indices entiers et transformées en
  embeddings appris dans le modèle. La durée est transformée en `log1p` puis normalisée
  (z-score appris sur Train uniquement).
- **Arêtes** : issues de `aretes.parquet` via `aretes_par_trace()`. Le type d'arête est stocké
  dans `edge_type` mais non utilisé directement par SAGEConv (architecture de base).
- **Label** : entier 0–10 issu de `traces.parquet`.

Les graphes sont construits une fois et mis en cache dans `checkpoints/cache/graphs_all.pt`.

## Entraînement

| Paramètre | Valeur retenue |
|---|---|
| Architecture | GraphSAGE |
| Couches | 2 SAGEConv |
| Hidden dim | 128 |
| Pooling | mean |
| Dropout | 0.3 |
| Learning rate | 1e-3 |
| Optimiseur | Adam |
| Fonction de perte | CrossEntropyLoss avec poids de classes (`poids_classes()`) |
| Batch size | 64 |
| Max époques | 60 |
| Early stopping | patience 10 sur F1 macro val |
| Graine | 42 |

La grille explorée contenait 5 configurations (hidden 64/128, couches 2/3, pooling mean/max, dropout 0.3/0.5).
La sélection s'est faite uniquement sur le F1 macro de **validation**.

## Résultats

### Validation (sélection du modèle)

Meilleur F1 macro val : **à compléter après exécution du notebook**

### Test (évaluation officielle — une seule fois)

| Métrique | Valeur |
|---|---|
| Précision macro | 0.8021 |
| Rappel macro | 0.8053 |
| **F1 macro** | **0.7874** |
| Temps d'entraînement | 97 min (CPU) |
| Temps de prédiction | 3.2 s |
| Machine | PC Linux CPU |

### F1 par type de panne

| Type de panne | F1 |
|---|---|
| Data_corruptBlk | 1.000 |
| Data_corruptMeta | 0.677 |
| Data_cutBlk | 1.000 |
| Data_cutMeta | 0.543 |
| Data_lossBlk | 0.999 |
| Data_lossMeta | 0.903 |
| Net_disconnectDN | 0.791 |
| Proc_killDN | 0.932 |
| Proc_suspendDN | 0.767 |
| Sys_deadDN | 0.468 |
| Sys_panicDN | 0.581 |

### Matrice de confusion (commentaire)

- `Data_corruptMeta` / `Data_cutMeta` : 314 traces de `Data_cutMeta` prédites comme `Data_corruptMeta`.
  Ces deux pannes produisent des erreurs similaires sur les métadonnées.
- `Sys_deadDN` / `Sys_panicDN` : forte confusion mutuelle. Les deux pannes arrêtent le DataNode,
  les traces sont quasi identiques structurellement.
- `Net_disconnectDN` confondu avec `Sys_panicDN` (143 cas) : les deux coupent la connexion réseau.

## Difficultés

- Python 3.14 génère un `FutureWarning` de PyG sur `torch.jit.script` (sans impact fonctionnel).
- La construction des graphes (28 419 traces) prend ~5 min la première fois ; le cache évite de la refaire.
- L'entraînement sur CPU prend 97 min pour explorer les 5 configurations.
- Les paires `Data_cutMeta`/`Data_corruptMeta` et `Sys_deadDN`/`Sys_panicDN` sont très difficiles
  à séparer même avec la structure du graphe.

## Limites

- Le type d'arête (`edge_type`) est stocké mais non exploité par SAGEConv. Une architecture
  `RGCNConv` (Relational GCN) pourrait améliorer les résultats en distinguant appels et successions.
- L'entraînement sur CPU est lent (97 min). Avec un GPU, la grille pourrait être élargie.
- Les embeddings catégoriels sont appris from scratch ; des embeddings pré-entraînés sur les logs
  pourraient améliorer la représentation.

## Reproduction

```bash
# 1. Environnement
cd /home/rida/Bureau/IA/LOGsentinel
source .venv/bin/activate

# 2. Vérifier les données
md5sum hdfs_v3/data/*.parquet   # comparer avec hdfs_v3/data/MANIFEST.txt

# 3. Lancer le notebook (construit les graphes, entraîne, génère les prédictions)
jupyter notebook hdfs_v3/members/rida/gnn.ipynb
# Exécuter toutes les cellules dans l'ordre

# 4. Évaluation officielle (depuis hdfs_v3/)
cd hdfs_v3
python evaluate.py --pred results/gnn_test.csv --model "GNN" --member Rida \
  --train-time 97.0 --pred-time 3.2 --machine "PC Linux CPU"
python scripts/classement.py
```

## Modèle sauvegardé

| Fichier | Emplacement |
|---|---|
| `gnn_best.pt` | `hdfs_v3/members/rida/checkpoints/gnn_best.pt` (local, ignoré par Git) |
| Destination Drive | `LOGsentinel modeles HDFS_v3/hdfs_v3_gnn_rida.pt` |

Contenu du checkpoint : `model_state`, `config`, `mu`, `sigma`, `val_f1`, `epoch`, `train_time_min`.
