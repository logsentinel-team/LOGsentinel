# Rapport GNN — Diagnostic des pannes HDFS_v3

## Principe du GNN

Un Graph Neural Network (GNN) est un modèle d'apprentissage profond conçu pour traiter des données
structurées en graphe. À chaque couche, chaque nœud agrège les représentations de ses voisins pour
mettre à jour sa propre représentation. Après plusieurs couches, chaque nœud encode une information
sur son voisinage local. Un pooling global agrège ensuite tous les nœuds en un vecteur de taille fixe,
utilisé pour la classification.

## Pourquoi représenter les traces HDFS comme des graphes

Une trace HDFS est un arbre d'appels distribués : le client appelle le NameNode, qui appelle les
DataNodes, qui peuvent s'appeler entre eux. Cette structure hiérarchique contient des informations
cruciales pour le diagnostic :

- **Où** dans l'arbre l'erreur se produit (client, NameNode, DataNode)
- **Comment** l'erreur se propage entre les nœuds
- **Quelles** opérations échouent et dans quel ordre

Les modèles classiques (Random Forest, XGBoost) résument cette structure en 90 caractéristiques
agrégées et perdent l'information topologique. Le GNN lit directement la structure.

## Architecture retenue

**GraphSAGE** (Hamilton et al., 2017) avec 2 couches SAGEConv.

Choix justifié par la robustesse aux graphes de tailles très variables (7 à 420 nœuds dans notre
dataset) et l'absence de normalisation par degré qui pénaliserait les nœuds très connectés.

```
Nœuds (étapes HDFS)
    ↓
Embeddings : op(16) + agent(4) + role(4) + erreur(16) + durée(1) = 41 dim
    ↓
SAGEConv(41→128) + ReLU + Dropout(0.3)
    ↓
SAGEConv(128→128) + ReLU + Dropout(0.3)
    ↓
Global Mean Pooling
    ↓
Linear(128→11) → softmax → type de panne
```

Paramètres totaux : ~15 500.

## Caractéristiques des nœuds

Chaque nœud (étape) est représenté par 5 valeurs :

| Caractéristique | Type | Traitement |
|---|---|---|
| Opération (`ops`) | Catégoriel (35 valeurs) | Embedding appris (16 dim) |
| Agent (`agents`) | Catégoriel (7 valeurs) | Embedding appris (4 dim) |
| Rôle (`roles`) | Catégoriel (3 valeurs) | Embedding appris (4 dim) |
| Erreur (`erreurs`) | Catégoriel (40 valeurs) | Embedding appris (16 dim) |
| Durée (`durees_ms`) | Numérique | log1p + z-score (paramètres appris sur Train) |

## Relations entre les nœuds

Deux types d'arêtes issues de `aretes.parquet` :
- **Type 0 — appel** : une étape en appelle une autre (relation parent→enfant dans l'arbre)
- **Type 1 — suite** : deux étapes consécutives dans le même fil d'exécution

## Méthodologie d'entraînement

- **Découpage** : 70% train (19 893), 15% val (4 263), 15% test (4 263), stratifié par type de panne
- **Fonction de perte** : CrossEntropyLoss avec poids de classes inversement proportionnels à la fréquence
- **Optimiseur** : Adam, lr=1e-3
- **Early stopping** : patience 10 sur le F1 macro de validation
- **Sélection** : meilleure configuration selon le F1 macro de **validation uniquement**
- **Graine** : 42 partout

## Hyperparamètres retenus

| Paramètre | Valeur |
|---|---|
| Couches SAGEConv | 2 |
| Hidden dimension | 128 |
| Pooling | mean |
| Dropout | 0.3 |
| Learning rate | 1e-3 |
| Batch size | 64 |

## Résultats officiels (Test)

| Métrique | Valeur |
|---|---|
| Précision macro | 0.8021 |
| Rappel macro | 0.8053 |
| **F1 macro** | **0.7874** |

### F1 par type de panne

| Type | F1 | Commentaire |
|---|---|---|
| Data_corruptBlk | 1.000 | Parfait |
| Data_cutBlk | 1.000 | Parfait |
| Data_lossBlk | 0.999 | Quasi-parfait |
| Proc_killDN | 0.932 | Très bon |
| Data_lossMeta | 0.903 | Bon malgré 17 traces seulement |
| Net_disconnectDN | 0.791 | Correct |
| Proc_suspendDN | 0.767 | Correct |
| Data_corruptMeta | 0.677 | Confondu avec Data_cutMeta |
| Sys_panicDN | 0.581 | Confondu avec Sys_deadDN |
| Data_cutMeta | 0.543 | Confondu avec Data_corruptMeta |
| Sys_deadDN | 0.468 | Le plus difficile |

## Matrice de confusion commentée

Les principales confusions sont :

1. **Data_cutMeta → Data_corruptMeta** (314/564 mal classées) : ces deux pannes corrompent les
   métadonnées d'un bloc, produisant des erreurs quasi identiques. La structure du graphe ne suffit
   pas à les distinguer.

2. **Sys_deadDN ↔ Sys_panicDN** : une machine arrêtée et une machine en panique système produisent
   des traces structurellement très similaires — connexion coupée, mêmes erreurs réseau.

3. **Net_disconnectDN → Sys_panicDN** (143 cas) : la déconnexion réseau ressemble à une panique
   système du point de vue des erreurs propagées.

## Limites du modèle

- **Types d'arêtes non exploités** : SAGEConv traite toutes les arêtes de la même façon. Une
  architecture RGCNConv distinguerait les appels des successions et pourrait améliorer les résultats.
- **Temps d'entraînement** : 97 min sur CPU. Un GPU réduirait ce temps à ~5 min et permettrait
  d'explorer une grille plus large.
- **Pannes structurellement similaires** : `Sys_deadDN`/`Sys_panicDN` et `Data_cutMeta`/`Data_corruptMeta`
  semblent indiscernables par la structure seule ; des caractéristiques textuelles des messages d'erreur
  pourraient aider.
