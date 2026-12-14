# Modèles du système

Les gros fichiers ne sont pas dans Git : chacun les télécharge depuis le Drive et les pose ici.

| Fichier | Où le trouver | Utilisé par |
|---|---|---|
| `ocsvm_sessions.joblib` | Drive, `LOGsentinel modeles HDFS_v1` | couche 2 (DT2) |
| `deeplog.pt` | Drive, `LOGsentinel modeles HDFS_v1` | couche 1 (DT1) |
| `xgboost_v3.joblib` | Drive, `LOGsentinel modeles HDFS_v3` | diagnostic (DT2), explication (ALE) |
| `deeplog.json` | ici, via Git | réglages de DeepLog (fenêtre 10, top_k 5, numérotation) |
| `regles_couche1.json` | ici, via Git | événements jamais vus en normal, maximums normaux (DT1) |
| `references_explication.json` | ici, via Git | médianes normales par numéro de session (ALE) |
| `fiches.json` | à écrire (DT1-06) | les 11 fiches de panne (ALE) |

D'où ils viennent : `hdfs_v1/temps_reel/` (README, scripts et résultats) et `hdfs_v3/modele_final/`.
Ne pas réentraîner : ces fichiers sont figés, choisis sur val et notés une seule fois sur test.
