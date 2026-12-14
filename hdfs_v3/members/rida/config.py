# Configuration centrale — GNN HDFS_v3 (Rida)
# Tous les hyperparamètres et chemins sont ici pour faciliter la reproductibilité.
from pathlib import Path

RACINE_MEMBRE = Path(__file__).resolve().parent
RACINE_V3    = RACINE_MEMBRE.parent.parent          # hdfs_v3/
RACINE_PROJET = RACINE_V3.parent                    # LOGsentinel/

DATA_DIR        = RACINE_V3 / "data"
RESULTS_DIR     = RACINE_V3 / "results"
CHECKPOINTS_DIR = RACINE_MEMBRE / "checkpoints"
FIGURES_DIR     = RACINE_MEMBRE / "figures"
METRICS_DIR     = RACINE_MEMBRE / "metrics"
CACHE_DIR       = RACINE_MEMBRE / "checkpoints" / "cache"

PRED_FILE   = RESULTS_DIR / "gnn_test.csv"
MODEL_FILE  = CHECKPOINTS_DIR / "gnn_best.pt"

GRAINE = 42
N_CLASSES = 11

# Tailles des vocabulaires (issues de vocabulaire.json)
N_OPS    = 35   # 0 = remplissage, 1-34 opérations
N_AGENTS = 7    # 0 = remplissage, 1-6
N_ROLES  = 3    # 0 client, 1 namenode, 2 datanode
N_ERREURS = 40  # 0 = pas d'erreur, 1-38 types, 39 = autre

# Dimensions des embeddings catégoriels
DIM_EMB_OP     = 16
DIM_EMB_AGENT  = 4
DIM_EMB_ROLE   = 4
DIM_EMB_ERR    = 16

# Dimension des features de nœud = DIM_EMB_OP + DIM_EMB_AGENT + DIM_EMB_ROLE + DIM_EMB_ERR + 1 (durée)
DIM_NODE = DIM_EMB_OP + DIM_EMB_AGENT + DIM_EMB_ROLE + DIM_EMB_ERR + 1

# Grille d'hyperparamètres à explorer (optimisation sur val uniquement)
GRILLE = [
    {"hidden": 64,  "n_couches": 2, "pooling": "mean", "dropout": 0.3, "lr": 1e-3},
    {"hidden": 128, "n_couches": 2, "pooling": "mean", "dropout": 0.3, "lr": 1e-3},
    {"hidden": 128, "n_couches": 3, "pooling": "mean", "dropout": 0.3, "lr": 1e-3},
    {"hidden": 128, "n_couches": 2, "pooling": "max",  "dropout": 0.3, "lr": 1e-3},
    {"hidden": 128, "n_couches": 2, "pooling": "mean", "dropout": 0.5, "lr": 5e-4},
]

# Paramètres d'entraînement
BATCH_SIZE    = 64
MAX_EPOCHS    = 60
PATIENCE      = 10   # early stopping sur F1 macro val
