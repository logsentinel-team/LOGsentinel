# Journal de la nuit (mode temps réel)

## 04:20 Préparation
- Lecture de consignes.md.
- Environnement : pas de .venv à la racine ni dans hdfs_v1, mais hdfs_v3/.venv existe (Python 3.12.1). Je l'utilise pour tout, comme demandé.
- Machine : Intel i7-7600U, 4 coeurs, 16 Go de mémoire, environ 16 Go libres sur le disque. Calcul sur CPU.
- Installation de shap et de torch (version CPU) dans hdfs_v3/.venv. Les autres paquets étaient déjà là.

## 04:23 Étape 0 : vérification des traces
- 575061 blocs, 11175629 lignes au total.
- Blocs dont Features diffère de events de sequences.parquet (longueur, ordre ou numéro) : 0.
- Blocs dont TimeInterval n'a pas la longueur n moins 1 : 0.
- Blocs dont les comptes recalculés diffèrent de E1 à E30 de counts.parquet : 0.
- Étiquettes et découpage identiques entre sequences.parquet et counts.parquet : True.
- Événement le plus grand vu dans les traces : E29.
- Conclusion : la correspondance est exacte, les temps de TimeInterval peuvent être utilisés.

## 04:24 Étape 1 : mesure des écarts (blocs normaux de train)
- 7693093 écarts. Part des écarts nuls : 60.13%. Résolution des temps : la seconde.
- Quantiles (s) : 50 % = 0, 75 % = 25, 90 % = 302, 95 % = 7608, 99 % = 25811, 99,9 % = 43140. Maximum : 53611.
- Durée des blocs (s) : médiane 22460, 90 % 49907, 99 % 53371.
  - X = 1 s : 34.98% des écarts dépassent X, 100.0% des blocs ont au moins une coupure
  - X = 2 s : 34.13% des écarts dépassent X, 100.0% des blocs ont au moins une coupure
  - X = 5 s : 32.16% des écarts dépassent X, 100.0% des blocs ont au moins une coupure
  - X = 10 s : 30.02% des écarts dépassent X, 99.9% des blocs ont au moins une coupure
  - X = 20 s : 26.51% des écarts dépassent X, 99.4% des blocs ont au moins une coupure
  - X = 30 s : 23.35% des écarts dépassent X, 98.0% des blocs ont au moins une coupure
  - X = 60 s : 17.27% des écarts dépassent X, 92.4% des blocs ont au moins une coupure
  - X = 120 s : 14.58% des écarts dépassent X, 91.9% des blocs ont au moins une coupure
  - X = 300 s : 10.02% des écarts dépassent X, 89.8% des blocs ont au moins une coupure
  - X = 600 s : 9.23% des écarts dépassent X, 88.1% des blocs ont au moins une coupure
  - X = 1800 s : 8.58% des écarts dépassent X, 84.7% des blocs ont au moins une coupure
  - X = 3600 s : 7.61% des écarts dépassent X, 78.5% des blocs ont au moins une coupure
- Figure : figures/ecarts.png, détail dans resultats/ecarts.json.
- Choix des X candidats. Les temps sont donnés à la seconde près et 60 % des écarts sont nuls. Avec X = 1 ou X = 2, toute pause d'une ou deux secondes au milieu d'une rafale coupe la session (35 % des écarts dépassent 1 s, contre 32 % pour 5 s) : une session ne contient alors souvent qu'une ligne, ce qui revient à refaire le travail de la couche 1 ligne par ligne, avec une alerte qui ne gagne au mieux que quelques secondes sur X = 5. Je retire donc 1 et 2. Je garde 5, 10, 20, 30, 60, 120, 300, 600, 1800, 3600 et infini (contrôle). Aucune valeur haute n'est absurde : même avec X = 3600, 78,5 % des blocs normaux ont encore au moins une coupure, car la durée médiane d'un bloc est d'environ 6 heures.
- Grille : la grille d'Assia diffère de celle des consignes. Comme demandé, je reprends celle d'Assia : nu dans {0,001 ; 0,01 ; 0,05}, gamma dans {scale ; 0,01 ; 0,1}.
- Délai pour X = infini : l'alerte arrive à la fin du bloc, je compte donc la durée du bloc (sans ajouter X). En pratique, on ne sait jamais qu'un bloc est fini, ce délai est un minimum.

## 04:25 Étape 2 : One-Class SVM sur sessions, boucle sur X (val)

## 04:27 Étape 6 : XGBoost v3 figé
- Réglages d'Assia repris : max_depth 5, learning_rate 0.3, arrêt anticipé 30 (log-loss val), poids des classes, 90 colonnes de colonnes_caract(). Arbres gardés : 112 (Assia : 112).
- F1 macro val 0.8717 (Assia : 0,8717), test 0.8468 (référence 0,847). evaluate.py : ligne ajoutée dans hdfs_v3/modele_final/summary_modele_final.csv.
- Sauvé : hdfs_v3/modele_final/xgboost_v3.joblib (modèle, colonnes, pannes, date, F1 val et test).
- SHAP : TreeExplainer fonctionne, exemple dans hdfs_v3/modele_final/verification_shap.md.
- X = 5 : F1 val 0.9287 (précision 0.9904, rappel 0.8742), nu 0.001, gamma scale, 4.72 sessions par bloc, délai médian 4988 s, q90 7161 s, entraînement 0.2 s, 143 s pour ce X.
- X = 10 : F1 val 0.9553 (précision 0.9144, rappel 1.0), nu 0.001, gamma scale, 4.44 sessions par bloc, délai médian 2404 s, q90 6875 s, entraînement 0.2 s, 124 s pour ce X.
- X = 20 : F1 val 0.9515 (précision 0.9074, rappel 1.0), nu 0.01, gamma scale, 4.00 sessions par bloc, délai médian 1985 s, q90 6873 s, entraînement 0.9 s, 115 s pour ce X.

## 04:31 Étape 3 : choix pour DeepLog avant le lancement
- Les 8 471 947 fenêtres des blocs normaux de train ne forment que 34 269 paires (fenêtre, cible) distinctes. Je garde les paires distinctes avec leur nombre d'apparitions et je tire les fenêtres de chaque époque en proportion avec torch.multinomial (c'est ce que fait WeightedRandomSampler, sans le coût d'un DataLoader). Cela revient à s'entraîner sur tous les blocs normaux de train.
- Un lot de 2048 fenêtres prend environ 0,6 s sur cette machine (pendant que l'étape 2 tourne aussi). Une époque complète durerait environ 40 min. Le script mesure la vitesse sur les 200 premiers lots et plafonne à 3 millions de fenêtres par époque si l'époque complète doit dépasser 15 min, comme le permettent les consignes.
- Réglages : fenêtre 10, LSTM 2 couches, taille cachée 64, embedding 32, Adam lr 0,001, lots de 2048, 20 époques au plus, arrêt anticipé après 3 époques sans baisse de la perte des fenêtres normales de val. On garde l'état de la meilleure époque.
- Chaque bloc donne n+1 prédictions (ses n événements puis la fin, numéro 31). La première prédiction part d'une fenêtre vide (que des 0) : elle vérifie donc aussi le premier événement du bloc.
- Part de surprises : surprises divisées par n+1 (le nombre de prédictions, fin comprise).
- Délai : temps de la ligne où se produit la première surprise. Si la première surprise est la fin de suite, je prends le temps de la dernière ligne (en vrai, la fin ne se voit qu'après la pause de fin de session, ce délai est donc un minimum).
- DeepLog tourne en même temps que la boucle de l'étape 2 : les temps mesurés des deux étapes sont donc plus longs que sur une machine libre.

## 04:32 Étape 3 : DeepLog corrigé
- Configuration : {"fenetre": 10, "embedding": 32, "cachee": 64, "couches": 2, "lr": 0.001, "batch": 2048, "epoques_max": 20, "patience": 3, "fenetres_par_epoque_max": null, "top_k_essayes": [5, 7, 9, 11], "scores_essayes": ["nombre", "part"]}
- X = 30 : F1 val 0.9688 (précision 0.9395, rappel 1.0), nu 0.001, gamma scale, 3.59 sessions par bloc, délai médian 3206 s, q90 6947 s, entraînement 0.2 s, 106 s pour ce X.
- Fenêtres de train (blocs normaux) : 8471947, dont 34269 paires distinctes. Fenêtres normales de val pour l'arrêt anticipé : 1549252 (3715 distinctes).
- X = 60 : F1 val 0.9967 (précision 0.9947, rappel 0.9988), nu 0.001, gamma 0.1, 2.64 sessions par bloc, délai médian 4684 s, q90 7187 s, entraînement 0.2 s, 80 s pour ce X.
- Durée prévue d'une époque complète : 26 min, plus que 15 min. Je plafonne à 3000000 fenêtres tirées par époque.
- X = 120 : F1 val 0.9673 (précision 0.9368, rappel 1.0), nu 0.001, gamma scale, 2.27 sessions par bloc, délai médian 2127 s, q90 7018 s, entraînement 0.2 s, 73 s pour ce X.
- X = 300 : F1 val 0.9964 (précision 0.9939, rappel 0.9988), nu 0.001, gamma scale, 1.76 sessions par bloc, délai médian 4926 s, q90 7362 s, entraînement 0.2 s, 60 s pour ce X.
- X = 600 : F1 val 0.9592 (précision 0.9215, rappel 1.0), nu 0.001, gamma scale, 1.71 sessions par bloc, délai médian 3460 s, q90 7547 s, entraînement 0.2 s, 59 s pour ce X.
- X = 1800 : F1 val 0.9869 (précision 0.9746, rappel 0.9996), nu 0.001, gamma 0.01, 1.55 sessions par bloc, délai médian 6525 s, q90 8956 s, entraînement 0.1 s, 55 s pour ce X.
- X = 3600 : F1 val 0.9602 (précision 0.9244, rappel 0.9988), nu 0.001, gamma 0.01, 1.40 sessions par bloc, délai médian 8445 s, q90 10873 s, entraînement 0.1 s, 52 s pour ce X.
- X = infini : F1 val 0.9985 (précision 0.9973, rappel 0.9996), nu 0.001, gamma 0.01, 1.00 sessions par bloc, délai médian 5180 s, q90 7400 s, entraînement 0.1 s, 36 s pour ce X.
- Meilleur F1 val : 0.9985. X choisi (le plus petit X à moins de 0,01 du meilleur) : 60 s, F1 val 0.9967, nu 0.001, gamma 0.1.
- Test (une seule fois), X = 60 : précision 0.9938, rappel 1.0, F1 0.9969 (VP 1116, FP 7, FN 0). Délai de détection sur les anomalies détectées : médiane 64 s, q90 122 s. evaluate.py : ligne ajoutée.
- Instantanés du X final sauvegardés : resultats/instantanes_X60.parquet (2152343 lignes).
- Vérification du délai (04:41). Le délai médian est de 4684 s sur val mais de 64 s sur test. Ce n'est pas une erreur de calcul : les blocs anormaux de test durent 4 s en médiane (une seule session en médiane, 1017 sur 1116 signalés dès la session 1), contre 5181 s et 3 sessions sur val. Le découpage dans le temps met en test la fin du journal, où les blocs anormaux sont courts. Le délai mesuré sur test n'est donc pas représentatif. Je retiens surtout celui de val pour comparer les X, et je le signale dans le compte rendu.
- Choix de X : le meilleur F1 val est celui de X = infini (0,9985). Les X à moins de 0,01 sont 60, 300 et infini ; le plus petit est 60 s, retenu. Remarque : le F1 val ne monte pas régulièrement avec X (30 : 0,969, 60 : 0,997, 120 : 0,967, 300 : 0,996, 600 : 0,959). Le réglage nu et gamma change d'un X à l'autre et le seuil au quantile 99,5 % rend le F1 sensible à quelques blocs. Le choix de 60 s reste fragile, à confirmer.

## 04:42 Étape 4 : règles de la couche 1
- Événements jamais vus dans un bloc normal de train : E1, E7, E8, E10, E12, E13, E14, E15, E17, E19, E24, E29, E30.
- Maximum normal par événement : E2 4, E3 203, E4 41, E5 12, E6 9, E9 3, E11 3, E16 5, E18 5, E20 2, E21 12, E22 1, E23 10, E25 5, E26 12, E27 1, E28 1.
- Médianes par numéro de session (X = 60 s) calculées sur 1718013 instantanés normaux de train : resultats/references_explication.json.
- Règles seules sur val : précision 1.0, rappel 0.1918, F1 0.3219, délai médian 4 s, q90 9 s.
- Règles seules sur test : précision 1.0, rappel 0.4875, F1 0.6554, délai médian 4 s, q90 7 s. evaluate.py : ligne ajoutée.
- Les règles n'ont aucun réglage : rien n'est choisi sur val, val sert seulement à les décrire.
- Époque 1 : perte train 0.4201, perte val normal 0.2100, 3000000 fenêtres tirées, 8.3 min.
- Époque 2 : perte train 0.2590, perte val normal 0.2047, 3000000 fenêtres tirées, 5.6 min.
- Époque 3 : perte train 0.2532, perte val normal 0.2047, 3000000 fenêtres tirées, 4.7 min.
- Époque 4 : perte train 0.2504, perte val normal 0.2026, 3000000 fenêtres tirées, 4.1 min.
- Époque 5 : perte train 0.2489, perte val normal 0.1996, 3000000 fenêtres tirées, 4.1 min.
- Époque 6 : perte train 0.2482, perte val normal 0.2067, 3000000 fenêtres tirées, 4.1 min.
- Époque 7 : perte train 0.2474, perte val normal 0.2023, 3000000 fenêtres tirées, 4.1 min.
- Époque 8 : perte train 0.2474, perte val normal 0.2013, 3000000 fenêtres tirées, 4.1 min.
- Arrêt anticipé après l'époque 8 (pas de progrès depuis 3 époques).
- top_k 5, score nombre : seuil 0, F1 val 0.7888 (précision 0.8693, rappel 0.7219).
- top_k 5, score part : seuil 0, F1 val 0.7888 (précision 0.8693, rappel 0.7219).
- top_k 7, score nombre : seuil 0, F1 val 0.6954 (précision 0.9417, rappel 0.5512).
- top_k 7, score part : seuil 0, F1 val 0.6954 (précision 0.9417, rappel 0.5512).
- top_k 9, score nombre : seuil 0, F1 val 0.6911 (précision 0.9617, rappel 0.5393).
- top_k 9, score part : seuil 0, F1 val 0.6911 (précision 0.9617, rappel 0.5393).
- top_k 11, score nombre : seuil 0, F1 val 0.549 (précision 0.9774, rappel 0.3817).
- top_k 11, score part : seuil 0, F1 val 0.549 (précision 0.9774, rappel 0.3817).
- Réglage choisi sur val : top_k 5, score nombre, seuil 0, F1 val 0.7888.
- Test (une seule fois) : précision 0.7288, rappel 0.9633, F1 0.8298 (VP 1075, FP 400, FN 41). Délai entre la première ligne et la première surprise, anomalies détectées : médiane 3 s, q90 36 s. evaluate.py : ligne ajoutée.
- Remarques (05:14). Pour chaque top_k, le seuil au quantile 99,5 % des blocs normaux de val vaut 0 : plus de 99,5 % des blocs normaux n'ont aucune surprise. Avec un seuil à 0, le nombre et la part de surprises donnent exactement les mêmes alertes (une surprise suffit). Les deux scores sont à égalité, je garde le nombre (premier de la liste). La comparaison demandée ne départage donc rien sur ces données.
- top_k 5 est le meilleur et c'est la plus petite valeur de la grille imposée. Une valeur plus petite pourrait faire mieux sur val, mais je n'ai pas élargi la grille pour rester dans les consignes. À essayer plus tard.
- La meilleure perte val a été obtenue à l'époque 5. Entraînement total : 8 époques de 3 millions de fenêtres.

## 05:14 Étape 5 : couches ensemble (test, réglages de val, aucun nouveau réglage)
- règles : précision 1.0, rappel 0.4875, F1 0.6554, délai médian 4 s, q90 7 s.
- DeepLog : précision 0.7288, rappel 0.9633, F1 0.8298, délai médian 3 s, q90 36 s.
- OCSVM sessions : précision 0.9938, rappel 1.0, F1 0.9969, délai médian 64 s, q90 122 s.
- règles + DeepLog + OCSVM sessions : précision 0.7357, rappel 1.0, F1 0.8477, délai médian 3 s, q90 44 s.
- règles + OCSVM sessions : précision 0.9938, rappel 1.0, F1 0.9969, délai médian 60 s, q90 122 s.
- DeepLog + OCSVM sessions : précision 0.7357, rappel 1.0, F1 0.8477, délai médian 3 s, q90 44 s.
- règles + DeepLog : précision 0.7288, rappel 0.9633, F1 0.8298, délai médian 3 s, q90 36 s.
- Tableau : resultats/couches_ensemble.csv. Ces F1 sont calculés par le script (même formule qu'evaluate.py), seules les couches seules sont passées par evaluate.py.

## 05:15 Étape 7 et ménage
- Figures figures/f1_selon_x.png et figures/delai_selon_x.png écrites. Compte rendu README.md écrit.
- Supprimés : le cache temporaire (cache/blocs.npz, journaux des exécutions) et les dossiers __pycache__ créés par mes scripts.
- Erreur : la suppression de data/HDFS_v1/Event_traces.csv a été refusée par l'outil (fichier hors de mes dossiers de travail). Je n'ai pas insisté. Il reste en place, à supprimer à la main ; commun.py sait lire le zip s'il manque.
- hdfs_v3/evaluate.py a aussi écrit hdfs_v3/modele_final/confusion/xgboost_v3_test.csv, que je garde.
- Aucun fichier existant des autres membres n'a été modifié (la modification de hdfs_v3/members/rida/readme.md était déjà là avant mon travail). Pas de git commit ni de push.

Terminé, 05:15.
