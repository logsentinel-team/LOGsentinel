# Mode temps réel : compte rendu de la nuit du 9 décembre 2026

## Ce qui a été fait et pourquoi

Un bloc HDFS vit de quelques secondes à 15 heures, par rafales séparées par de longs silences. Attendre la fin du bloc pour le noter n'est pas du temps réel. L'équipe a choisi deux couches :

- couche 1, à chaque ligne : des règles simples et DeepLog ;
- couche 2, à la fin de chaque session de bloc (pas de ligne pendant X secondes) : le One-Class SVM d'Assia, appliqué aux compteurs cumulés depuis le début du bloc.

Cette nuit : mesure des écarts entre lignes, recherche du meilleur X pour le One-Class SVM, correction et réentraînement de DeepLog, calcul des règles, évaluation des couches ensemble, et XGBoost v3 figé pour le diagnostic.

Règles respectées : découpage fourni, graine 42, modèles non supervisés entraînés sur les blocs normaux de train, seuil au quantile 99,5 % des blocs normaux de val (`seuil()`), réglages choisis sur val, un seul passage sur test par modèle final, notes officielles avec `evaluate.py` vers `resultats/summary_temps_reel.csv`.

Avant tout, les traces `Event_traces.csv` ont été comparées aux fichiers communs : les suites d'événements sont identiques pour les 575 061 blocs, et chaque `TimeInterval` a bien n moins 1 valeurs. Les temps sont donc utilisables.

## Mesure des écarts

Sur les 7,7 millions d'écarts entre lignes consécutives des blocs normaux de train (figure `figures/ecarts.png`) :

| mesure | valeur |
|---|---|
| écarts nuls | 60,1 % |
| quantile 50 % | 0 s |
| quantile 75 % | 25 s |
| quantile 90 % | 302 s |
| quantile 95 % | 7 608 s |
| quantile 99 % | 25 811 s |
| quantile 99,9 % | 43 140 s |
| durée médiane d'un bloc | 22 460 s (environ 6 h) |

Les temps sont à la seconde près. X = 1 et X = 2 ont été retirés : ils coupent au milieu des rafales (35 % des écarts dépassent 1 s, contre 32 % pour 5 s), une session ne contient alors souvent qu'une ligne et on refait le travail de la couche 1. X essayés : 5, 10, 20, 30, 60, 120, 300, 600, 1800, 3600 secondes, et infini (le bloc entier) comme contrôle.

## Le One-Class SVM sur sessions

Préparation reprise du notebook d'Assia : colonnes E1 à E30, échantillon de 20 000 instantanés de blocs normaux de train, StandardScaler, grille d'Assia (nu dans 0,001, 0,01, 0,05 ; gamma dans scale, 0,01, 0,1). Score d'un bloc : le maximum sur ses instantanés. Délai : temps entre la première ligne du bloc et la fin de la première session signalée, plus X (pour X infini, la durée du bloc).

| X (s) | F1 val | précision | rappel | sessions par bloc | délai médian val (s) | délai q90 val (s) | nu, gamma |
|---|---|---|---|---|---|---|---|
| 5 | 0,9287 | 0,9904 | 0,8742 | 4,72 | 4 988 | 7 161 | 0,001, scale |
| 10 | 0,9553 | 0,9144 | 1,0000 | 4,44 | 2 404 | 6 875 | 0,001, scale |
| 20 | 0,9515 | 0,9074 | 1,0000 | 4,00 | 1 985 | 6 873 | 0,01, scale |
| 30 | 0,9688 | 0,9395 | 1,0000 | 3,59 | 3 206 | 6 947 | 0,001, scale |
| 60 | 0,9967 | 0,9947 | 0,9988 | 2,64 | 4 685 | 7 187 | 0,001, 0,1 |
| 120 | 0,9673 | 0,9368 | 1,0000 | 2,27 | 2 127 | 7 018 | 0,001, scale |
| 300 | 0,9964 | 0,9939 | 0,9988 | 1,76 | 4 926 | 7 362 | 0,001, scale |
| 600 | 0,9592 | 0,9215 | 1,0000 | 1,71 | 3 460 | 7 547 | 0,001, scale |
| 1800 | 0,9869 | 0,9746 | 0,9996 | 1,55 | 6 525 | 8 956 | 0,001, 0,01 |
| 3600 | 0,9602 | 0,9244 | 0,9988 | 1,40 | 8 445 | 10 873 | 0,001, 0,01 |
| infini | 0,9985 | 0,9973 | 0,9996 | 1,00 | 5 181 | 7 400 | 0,001, 0,01 |

Le contrôle X infini redonne le F1 val d'Assia (0,9985, mêmes réglages nu 0,001 et gamma 0,01). Figures : `figures/f1_selon_x.png` et `figures/delai_selon_x.png`.

X choisi : 60 secondes. Règle fixée à l'avance : le plus petit X dont le F1 val est à moins de 0,01 du meilleur (0,9985). Les X qui passent sont 60, 300 et infini, et 60 est le plus petit. Le F1 ne monte pas régulièrement avec X (30 : 0,969 ; 60 : 0,997 ; 120 : 0,967) : le meilleur couple nu et gamma change d'un X à l'autre et quelques blocs suffisent à déplacer le seuil. Le choix de 60 s reste donc fragile.

Le délai ne baisse pas non plus régulièrement avec X. Sur val, beaucoup d'anomalies ne deviennent visibles que dans la troisième session ou plus tard. Le moment où l'anomalie apparaît dans le bloc compte plus que X.

## Résultats sur test

Chaque modèle final est passé une seule fois sur test. Référence : One-Class SVM sur le bloc entier, F1 test 0,965 (ligne d'Assia dans `results/summary.csv`).

| modèle | précision | rappel | F1 test | délai médian (s) | délai q90 (s) |
|---|---|---|---|---|---|
| référence bloc entier (Assia) | 0,9323 | 1,0000 | 0,965 | fin du bloc | |
| OCSVM sur sessions, X = 60 s | 0,9938 | 1,0000 | 0,9969 | 64 | 122 |
| DeepLog corrigé | 0,7288 | 0,9633 | 0,8298 | 3 | 36 |
| règles de la couche 1 | 1,0000 | 0,4875 | 0,6554 | 4 | 7 |

Couches ensemble sur test (un bloc est signalé si une des couches le signale ; aucun nouveau réglage) :

| couches | précision | rappel | F1 | délai médian (s) | délai q90 (s) |
|---|---|---|---|---|---|
| règles + DeepLog + OCSVM | 0,7357 | 1,0000 | 0,8477 | 3 | 44 |
| règles + OCSVM | 0,9938 | 1,0000 | 0,9969 | 60 | 122 |
| DeepLog + OCSVM | 0,7357 | 1,0000 | 0,8477 | 3 | 44 |
| règles + DeepLog | 0,7288 | 0,9633 | 0,8298 | 3 | 36 |

Lecture :

- L'OCSVM sur sessions de 60 s fait aussi bien que le bloc entier, et même mieux sur test (7 fausses alertes contre 81).
- Les règles ne donnent jamais de fausse alerte et alertent en quelques secondes, mais ne trouvent qu'une partie des anomalies. Ajoutées à l'OCSVM, elles ne changent pas le F1 et avancent un peu l'alerte.
- DeepLog alerte très tôt, mais ses 400 fausses alertes font baisser le F1 dès qu'on l'ajoute. Sa précision n'est pas suffisante pour déclencher seule une alerte. Mieux vaut l'utiliser comme signal précoce à confirmer par l'OCSVM.
- Recommandation : règles + OCSVM sur sessions de 60 s pour l'alerte, DeepLog comme indice affiché à côté.

Attention aux délais sur test : les blocs anormaux de test durent 4 s en médiane (la fin du journal tombe dans test), contre plus d'une heure sur val. Les délais de test sont donc très courts et peu représentatifs. Les délais de val (tableau des X) donnent une idée plus juste.

## DeepLog corrigé

Corrections apportées par rapport au notebook d'Abdelghani (non modifié) :

1. Entraînement sur tous les blocs normaux de train : les 8,47 millions de fenêtres (34 269 paires distinctes) sont tirées en proportion de leur nombre d'apparitions.
2. Comparaison sur val du nombre et de la part de surprises. Le seuil vaut 0 dans tous les cas (plus de 99,5 % des blocs normaux de val n'ont aucune surprise), donc les deux scores donnent les mêmes alertes. Le nombre est gardé.
3. Fenêtre 10, LSTM 2 couches, taille cachée 64, top_k dans 5, 7, 9, 11, arrêt anticipé sur la perte des fenêtres normales de val (arrêt à l'époque 8, meilleure époque : la 5). Une époque complète aurait duré environ 26 min : plafond de 3 millions de fenêtres tirées par époque.
4. Un seul script reproductible, graine 42.
5. Numéros séparés : 0 pour le remplissage, 1 à 30 pour les événements, 31 pour la fin.

Réglage choisi sur val : top_k 5, F1 val 0,7888. Avant correction : F1 test 0,3065.

## XGBoost v3 figé

Réglages d'Assia repris (max_depth 5, learning_rate 0,3, arrêt anticipé, poids des classes, 90 colonnes). 112 arbres, comme chez Assia.

- Fichier : `hdfs_v3/modele_final/xgboost_v3.joblib` (modèle, colonnes ordonnées, noms des pannes, date, F1 val et test).
- F1 macro val 0,8717, F1 macro test 0,8468 (`hdfs_v3/modele_final/summary_modele_final.csv`), identique à la ligne d'Assia.
- SHAP TreeExplainer fonctionne : exemple dans `hdfs_v3/modele_final/verification_shap.md`.

## Limites et suite

- Le choix de X = 60 s repose sur un F1 val irrégulier selon X. Il faudrait le confirmer, par exemple en refaisant le tirage de l'échantillon avec d'autres graines, ou avec une grille nu et gamma plus fine.
- Les délais de test sont faussés par des blocs anormaux très courts. Il faut juger le délai sur val.
- DeepLog : top_k 5 est la plus petite valeur essayée, une valeur plus petite pourrait faire mieux. Le seuil à 0 rend inutile le choix entre nombre et part de surprises. Sa précision sur test (0,73) reste faible.
- Le délai DeepLog est celui de la première surprise. Si la surprise est la fin de suite, on prend le temps de la dernière ligne : en vrai, on ne voit la fin qu'après la pause de fin de session.
- Les règles et l'OCSVM utilisent seulement les compteurs E1 à E30. Les règles déclenchent sur la première ligne anormale, sans tenir compte du moment dans le bloc.
- Les médianes par session (`references_explication.json`) sont prêtes pour les messages d'explication mais pas encore branchées dans une chaîne complète.
- Les temps d'entraînement ont été mesurés pendant que deux étapes tournaient en même temps.

## Fichiers produits

Dans `hdfs_v1/temps_reel/` :

- `commun.py` : chargement des données, découpage en sessions, mesures, journal.
- `etape0_verification.py`, `etape1_ecarts.py`, `etape2_ocsvm.py`, `etape4_regles.py`, `etape5_ensemble.py`, `etape7_figures.py`, `deeplog/deeplog.py`.
- `resultats/` : `ecarts.json`, `historique_ocsvm.csv`, `ocsvm_sessions_test.csv` et `_delais.csv`, `instantanes_X60.parquet`, `historique_deeplog.csv`, `deeplog_test.csv` et `_delais.csv`, `regles_couche1.json`, `references_explication.json`, `regles_evaluation.csv`, `regles_test.csv` et `_delais.csv`, `couches_ensemble.csv`, `summary_temps_reel.csv`.
- `modeles/` : `ocsvm_sessions.joblib` (modèle, scaler, colonnes, seuil, X, nu, gamma, date), `deeplog.pt` et `deeplog.json`.
- `figures/` : `ecarts.png`, `f1_selon_x.png`, `delai_selon_x.png`.
- `journal.md`, ce `README.md`.

Dans `hdfs_v3/modele_final/` : `figer_xgboost.py`, `xgboost_v3.joblib`, `xgboost_v3_test.csv`, `summary_modele_final.csv`, `verification_shap.md`, et `confusion/xgboost_v3_test.csv` (matrice écrite automatiquement par `hdfs_v3/evaluate.py`).

## Relancer

Avec l'environnement `hdfs_v3/.venv`, depuis `hdfs_v1/temps_reel/`. Si `data/HDFS_v1/Event_traces.csv` n'existe pas, `commun.py` le lit directement dans `data/HDFS_v1.zip`. Ce fichier n'a pas pu être supprimé cette nuit (suppression refusée par l'outil) : il est toujours là, à supprimer à la main si on veut gagner 125 Mo. Le premier script crée un cache `cache/blocs.npz`, à supprimer ensuite.

```
python etape0_verification.py
python etape1_ecarts.py
python etape2_ocsvm.py          # boucle sur X, choix de X, test ; --choix pour refaire seulement le choix et le test
python deeplog/deeplog.py       # environ 45 min sur CPU
python etape4_regles.py         # après l'étape 2 (lit X dans le modèle)
python etape5_ensemble.py       # après les étapes 2, 3 et 4
python etape7_figures.py
python ../../hdfs_v3/modele_final/figer_xgboost.py
```

Les passages sur test écrivent dans `summary_temps_reel.csv` : evaluate.py refuse une deuxième ligne du même modèle. Pour relancer, il faut d'abord retirer ce fichier ou ses lignes, ce qui revient à repasser le test.
