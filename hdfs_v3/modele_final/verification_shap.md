# Vérification de SHAP sur XGBoost v3 figé

Modèle : `hdfs_v3/modele_final/xgboost_v3.joblib`. Explication : `shap.TreeExplainer` (shap 0.54.1).

Trace de test examinée : `001362A0AB5FBE11` (première trace de test).
Vraie panne : Data_corruptBlk. Panne prédite : Data_corruptBlk (probabilité 1.000).

Les 3 plus fortes contributions à la classe prédite (valeurs SHAP, en log-odds) :

| colonne | valeur dans la trace | contribution |
|---|---|---|
| op_rpc_reportbadblocks | 12 | +10.2221 |
| duree_moy_ms | 185.421 | +0.2793 |
| op_sendblock | 12 | +0.1116 |

Forme du tableau renvoyé par shap_values : (1, 90, 11). TreeExplainer fonctionne sur ce modèle.
