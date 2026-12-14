# model.py — Architecture GNN (GraphSAGE) pour HDFS_v3 (Rida)
#
# Choix : GraphSAGE (SAGEConv) plutôt que GCN car :
#   - robuste aux graphes de tailles très variables (7 à 420 nœuds)
#   - agrégation par moyenne des voisins, pas de normalisation par degré
#     qui peut poser problème sur des graphes très denses ou très creux
#   - performances généralement meilleures sur des graphes hétérogènes
#
# Architecture :
#   Embeddings catégoriels (op, agent, role, erreur) + durée normalisée
#   → 2 ou 3 couches SAGEConv + ReLU + Dropout
#   → Global Pooling (mean ou max)
#   → Linear → 11 classes
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import SAGEConv, global_mean_pool, global_max_pool

from config import (N_OPS, N_AGENTS, N_ROLES, N_ERREURS,
                    DIM_EMB_OP, DIM_EMB_AGENT, DIM_EMB_ROLE, DIM_EMB_ERR,
                    DIM_NODE, N_CLASSES)


class GNNClassifier(nn.Module):
    """GraphSAGE pour la classification multiclasse des pannes HDFS.

    Paramètres
    ----------
    hidden    : dimension des couches cachées
    n_couches : 2 ou 3 couches SAGEConv
    pooling   : "mean" ou "max"
    dropout   : taux de dropout entre les couches
    """

    def __init__(self, hidden=128, n_couches=2, pooling="mean", dropout=0.3):
        super().__init__()
        assert n_couches in (2, 3)
        assert pooling in ("mean", "max")
        self.pooling = pooling

        # Embeddings catégoriels — les indices bruts sont dans x[:, 0:4]
        self.emb_op    = nn.Embedding(N_OPS,     DIM_EMB_OP)
        self.emb_agent = nn.Embedding(N_AGENTS,  DIM_EMB_AGENT)
        self.emb_role  = nn.Embedding(N_ROLES,   DIM_EMB_ROLE)
        self.emb_err   = nn.Embedding(N_ERREURS, DIM_EMB_ERR)

        # DIM_NODE = DIM_EMB_OP + DIM_EMB_AGENT + DIM_EMB_ROLE + DIM_EMB_ERR + 1
        in_dim = DIM_NODE

        # Couches SAGEConv
        self.convs = nn.ModuleList()
        self.convs.append(SAGEConv(in_dim, hidden))
        for _ in range(n_couches - 1):
            self.convs.append(SAGEConv(hidden, hidden))

        self.dropout = nn.Dropout(dropout)
        self.classifier = nn.Linear(hidden, N_CLASSES)

    def _embed(self, x):
        """Transforme les indices bruts + durée en vecteur de features."""
        # x shape : (n_noeuds, 5)  — [op, agent, role, err, duree_norm]
        idx = x[:, :4].long()
        duree = x[:, 4:5]          # (n, 1)

        e_op    = self.emb_op(idx[:, 0])
        e_agent = self.emb_agent(idx[:, 1])
        e_role  = self.emb_role(idx[:, 2])
        e_err   = self.emb_err(idx[:, 3])

        return torch.cat([e_op, e_agent, e_role, e_err, duree], dim=1)

    def forward(self, x, edge_index, batch):
        h = self._embed(x)

        for conv in self.convs:
            h = conv(h, edge_index)
            h = F.relu(h)
            h = self.dropout(h)

        # Global pooling : agrège tous les nœuds d'un même graphe
        if self.pooling == "mean":
            h = global_mean_pool(h, batch)
        else:
            h = global_max_pool(h, batch)

        return self.classifier(h)   # logits (batch_size, 11)


def creer_modele(hidden=128, n_couches=2, pooling="mean", dropout=0.3):
    """Instancie le modèle avec les hyperparamètres donnés."""
    return GNNClassifier(hidden=hidden, n_couches=n_couches,
                         pooling=pooling, dropout=dropout)
