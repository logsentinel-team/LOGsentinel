# Consignes pour la nuit : entraînements du mode temps réel

Tu travailles seul toute la nuit, sans poser de question à personne. Si un point n'est pas clair, prends le choix le plus raisonnable, note-le dans `journal.md` et continue. Si une étape échoue, essaie de la corriger ; si tu n'y arrives pas, note l'erreur dans le journal et passe à l'étape suivante.

## Contexte

Projet LogSentinel (détection d'anomalies dans les logs HDFS, puis diagnostic des pannes avec les traces). L'équipe a choisi :
- v1 (détection) : One-Class SVM ;
- v3 (diagnostic) : XGBoost.

Problème découvert : un bloc HDFS vit de quelques secondes à 15 heures, par rafales d'activité séparées par de longs silences. Attendre la fin du bloc n'est pas du temps réel. Décision de l'équipe :
- couche 1, à chaque ligne : règles (événement jamais vu en normal, compte au-dessus du maximum normal) et DeepLog (événement surprenant) ;
- couche 2, à la fin de chaque session de bloc : One-Class SVM. Une session se termine quand le bloc ne reçoit plus de ligne pendant X secondes. Les compteurs sont cumulés : une nouvelle session du même bloc repart des compteurs précédents (on ne remet pas à zéro), et chaque fin de session donne une nouvelle ligne (un instantané cumulé).

Ta mission : trouver le meilleur X pour le One-Class SVM, corriger et réentraîner DeepLog, calculer les valeurs des règles de la couche 1, figer XGBoost v3, et écrire un compte rendu clair.

## Règles du projet (obligatoires)

- Découpage fourni : colonne `split` (train, val, test), découpage dans le temps. Ne jamais le refaire.
- Graine 42 partout.
- Modèles non supervisés entraînés sur les blocs normaux de train uniquement.
- Seuil : quantile 99,5 % des scores des blocs normaux de val (fonction `seuil()` de `hdfs_v1/donnees.py`).
- Tous les réglages se choisissent sur val. Le test sert une seule fois par modèle final, à la fin.
- Score officiel : `hdfs_v1/evaluate.py` (F1 au niveau du bloc) et `hdfs_v3/evaluate.py` (F1 macro). Utilise toujours l'option `--summary` vers un fichier dans `hdfs_v1/temps_reel/resultats/`, jamais le `results/summary.csv` de l'équipe.

## Ce que tu ne dois pas faire

- Ne modifie aucun fichier existant du dépôt (notebooks des membres, `results/`, `classement.md`, `summary.csv`, scripts communs). Tu écris seulement dans `hdfs_v1/temps_reel/` et `hdfs_v3/modele_final/`.
- Pas de git commit, pas de git push.
- Rien en dehors du dossier LOGsentinel.

## Données

- `hdfs_v1/data/counts.parquet` : une ligne par bloc (`block_id`, `label`, `split`, E1 à E30, `duration_s`...).
- `hdfs_v1/data/sequences.parquet` : une ligne par bloc, `events` = suite des événements dans l'ordre.
- `data/HDFS_v1/Event_traces.csv` (déjà extrait du zip) : `BlockId`, `Features` (suite des événements, par exemple `[E5,E22,...]`) et `TimeInterval` (écarts en secondes entre événements consécutifs, longueur n moins 1). C'est la source des temps.
- Vérifie d'abord que, pour chaque bloc, `Features` correspond à `events` de `sequences.parquet` (même ordre, même numérotation). Écris le résultat de la vérification dans le journal. Les étiquettes et le découpage viennent toujours de `counts.parquet`.
- `hdfs_v3/data/traces.parquet` et `hdfs_v3/donnees.py` pour XGBoost.

## Environnement

- Utilise l'environnement virtuel existant du dépôt s'il y en a un (`.venv` à la racine, ou dans `hdfs_v1` ou `hdfs_v3`), sinon crée `.venv` à la racine.
- Installe ce qui manque : `pandas pyarrow scikit-learn matplotlib joblib xgboost shap`, et PyTorch version CPU : `pip install torch --index-url https://download.pytorch.org/whl/cpu`.
- Écris des scripts Python (`.py`) lancés depuis le terminal, pas des notebooks. Pour les étapes longues, affiche la progression et écris dans le journal.

## Étape 1 : mesurer les écarts et choisir les X candidats

1. Pour tous les blocs normaux de train, prends tous les écarts entre lignes consécutives d'un même bloc (`TimeInterval`).
2. Calcule leur distribution : part des écarts nuls, quantiles 50, 75, 90, 95, 99, 99,9 %, et un histogramme en échelle log (`figures/ecarts.png`).
3. Candidats de X : pars de cette liste, `1, 2, 5, 10, 20, 30, 60, 120, 300, 600, 1800, 3600` secondes. Retire les valeurs absurdes d'après la mesure et explique pourquoi dans le journal. Ajoute toujours `infini` (le bloc entier) comme contrôle : il doit retrouver à peu près le F1 de 0,965 de l'équipe.

## Étape 2 : One-Class SVM sur les sessions, pour chaque X

Commence par lire `hdfs_v1/members/assia/one_class_svm.ipynb` pour reprendre exactement sa préparation (colonnes utilisées, mise à l'échelle, échantillon de 20 000 lignes, réglages nu et gamma testés). Garde la même préparation pour que la comparaison avec 0,965 soit juste.

Pour chaque X :
1. Découpe chaque bloc en sessions : une nouvelle session commence quand l'écart avec la ligne précédente dépasse X.
2. À la fin de chaque session, prends l'instantané des compteurs cumulés E1 à E30 depuis le début du bloc. Garde aussi, pour chaque instantané, le temps écoulé entre la première ligne du bloc et la fin de la session.
3. Entraînement : échantillon de 20 000 instantanés tirés des blocs normaux de train (graine 42). Petite grille sur val : nu dans {0,001 ; 0,005 ; 0,01}, gamma dans {0,001 ; 0,01 ; 0,1}, ou la grille d'Assia si elle est différente.
4. Score d'un bloc = score maximal parmi ses instantanés (un bloc est anormal dès qu'une session l'est). Seuil = `seuil()` sur les scores des blocs normaux de val.
5. Note pour chaque X : F1, précision et rappel sur val, nombre moyen de sessions par bloc, temps d'entraînement, et le délai de détection sur les blocs anormaux de val détectés (médiane et quantile 90 % du temps entre la première ligne du bloc et le moment de l'alerte, c'est-à-dire la fin de la première session signalée plus X).
6. Ajoute une ligne dans `resultats/historique_ocsvm.csv` (toutes les valeurs ci-dessus et les réglages choisis).

Gestion de la place sur le disque : ne garde sur le disque que le modèle du meilleur X trouvé jusque-là (`modeles/ocsvm_sessions.joblib`). Quand un X fait mieux, remplace le fichier. Les instantanés se calculent en mémoire, ne les sauvegarde pas, sauf ceux du X final (en parquet, à la fin). L'historique CSV garde tout ce qui a été essayé.

Choix final de X, sur val uniquement : le plus petit X dont le F1 val est à moins de 0,01 du meilleur F1 val (un X plus petit donne une alerte plus rapide). Explique le choix dans le compte rendu.

Puis, une seule fois : passe sur test avec le X choisi, écris `resultats/ocsvm_sessions_test.csv` (`block_id,score,pred`) et note-le avec `hdfs_v1/evaluate.py --summary hdfs_v1/temps_reel/resultats/summary_temps_reel.csv`. Calcule aussi le délai de détection sur test.

Le fichier du modèle final contient : le modèle, le scaler, la liste des colonnes, le seuil, X, nu, gamma, la date.

## Étape 3 : corriger et réentraîner DeepLog

Lis `hdfs_v1/members/abdelghani/deeplog.ipynb` pour comprendre le travail existant, mais ne le modifie pas. Écris ta version dans `hdfs_v1/temps_reel/deeplog/`.

Problèmes trouvés dans la version actuelle, à corriger :
1. Entraînement sur les suites uniques seulement (13 751 au lieu d'environ 390 000 blocs normaux) : la fréquence des motifs est perdue. Entraîne sur tous les blocs normaux de train. Pour aller plus vite, tu peux garder les suites uniques avec leur nombre d'apparitions et tirer les fenêtres en proportion (`WeightedRandomSampler`), c'est équivalent.
2. Règle de décision mal adaptée : un nombre brut de surprises favorise les longs blocs normaux. Compare sur val deux scores de bloc : le nombre de surprises et la part de surprises (surprises divisées par le nombre d'événements). Garde le meilleur.
3. Réglages trop petits : fenêtre 10, LSTM à 2 couches, taille cachée 64, top_k dans {5, 7, 9, 11}, assez d'époques avec arrêt anticipé sur la perte des fenêtres normales de val.
4. Le notebook mélange plusieurs exécutions (le readme dit 0,8125 sur val, le notebook 0,416) : ta version doit être reproductible de bout en bout.
5. Le marqueur de fin de suite et l'événement E30 partagent la même sortie : utilise des numéros séparés (0 pour le remplissage, 1 à 30 pour les événements, 31 pour la fin).

Limite de temps : si une époque dure plus de 15 minutes, plafonne le nombre de fenêtres tirées par époque (par exemple 3 millions) et note-le.

Évaluation : seuil avec `seuil()` sur val_normal, choix des réglages sur val, un seul passage sur test, fichier `resultats/deeplog_test.csv`, note avec `evaluate.py` et le même `--summary` que plus haut. Calcule aussi, pour les blocs anormaux de test détectés, le délai entre la première ligne du bloc et la première surprise (avec `TimeInterval`) : c'est la force de DeepLog en temps réel.

Historique dans `resultats/historique_deeplog.csv`, un seul modèle gardé : `modeles/deeplog.pt` (avec la configuration dans un `.json` à côté).

## Étape 4 : règles de la couche 1 et références pour l'explication

À partir des blocs normaux de train :
1. Liste des événements jamais vus dans un bloc normal.
2. Maximum normal de chaque événement (sur les compteurs cumulés).
3. Médiane de chaque événement dans les instantanés normaux du X choisi, par numéro de session (1, 2, 3, puis 4 et plus) : servira à écrire « E26 : 0 fois, contre 3 d'habitude ».

Sauve-les dans `resultats/regles_couche1.json` et `resultats/references_explication.json`.

Évalue les règles seules sur val puis test (bloc anormal si une règle se déclenche) : précision, rappel, F1, délai de détection.

## Étape 5 : évaluation des couches ensemble

Sur test, avec les réglages déjà choisis sur val (pas de nouveau réglage) : un bloc est signalé si les règles, ou DeepLog, ou le One-Class SVM sur sessions le signale. Note précision, rappel, F1 et délai médian. Fais aussi les combinaisons utiles (règles plus OCSVM, DeepLog plus OCSVM). Mets tout dans `resultats/couches_ensemble.csv`.

## Étape 6 : figer XGBoost v3

1. Lis `hdfs_v3/members/assia/xgboost.ipynb` et reprends exactement ses réglages et sa préparation (poids des classes, colonnes avec `colonnes_caract()`).
2. Réentraîne sur train (graine 42), vérifie le F1 macro sur test avec `hdfs_v3/evaluate.py --summary hdfs_v3/modele_final/summary_modele_final.csv` : il doit être proche de 0,847.
3. Sauve `hdfs_v3/modele_final/xgboost_v3.joblib` : le modèle, la liste ordonnée des colonnes, les noms des pannes, la date, le F1 macro val et test.
4. Vérifie que `shap.TreeExplainer` fonctionne sur une trace de test et écris l'exemple (les 3 plus fortes contributions) dans `hdfs_v3/modele_final/verification_shap.md`.

## Étape 7 : compte rendu

Écris `hdfs_v1/temps_reel/README.md`, en français, clair et court :
- ce qui a été fait et pourquoi ;
- la mesure des écarts et les X essayés ;
- le tableau des X (F1 val, délai, sessions par bloc), le X choisi et pourquoi ;
- les résultats test : OCSVM sur sessions, DeepLog corrigé, règles, couches ensemble, à côté de la référence bloc entier (0,965) ;
- XGBoost figé : chemin, F1 ;
- les limites et ce qu'il reste à faire ;
- la liste des fichiers produits et comment relancer chaque étape.

Ajoute deux figures dans `figures/` : F1 val selon X, et délai médian selon X.

## Style d'écriture pour tous les fichiers produits

Français, phrases simples. Pas de tirets longs, pas de symboles comme flèches ou signes approximatifs dans le texte, pas d'émojis, pas de gras éparpillé, pas de formules toutes faites. Noms de fichiers simples, sans accents.

## Journal

Tiens `hdfs_v1/temps_reel/journal.md` à jour : heure, étape, résultat, problème rencontré, décision prise.

## Ménage à la fin

- Supprime `data/HDFS_v1/Event_traces.csv` (il peut être réextrait du zip) et tout fichier temporaire que tu as créé.
- Ne garde que : les scripts, `resultats/`, `figures/`, `modeles/` (meilleurs modèles seulement), le README, le journal, et les instantanés du X final.
- Dernière ligne du journal : « Terminé », avec l'heure.
