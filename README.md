# LOGsentinel

Projet d'intelligence artificielle, Génie Informatique 5e année, ENSA Marrakech.
Équipe : Mouad, Assia, Oumnia, Abdelghani, Reda, Rida.

LOGsentinel lit les logs d'un cluster Hadoop, apprend le comportement normal et lève des alertes expliquées.
Règle des encadrants : nous entraînons nos propres modèles (pas d'appel à une API, pas d'IA générative).

## Les étapes du projet

| Étape | Contenu | Dossier | État |
|---|---|---|---|
| 1. Choix des modèles sur HDFS_v1 | chaque membre entraîne et teste un ou deux modèles sur les mêmes données ; on compare et on garde les 2 ou 3 meilleurs | [`hdfs_v1/`](hdfs_v1/) | fait |
| 2. Diagnostic sur HDFS_v3 | sur les traces HDFS_v3, trouver le type de panne des blocs que l'étape 1 a détectés comme anormaux | [`hdfs_v3/`](hdfs_v3/) | fait |
| 3. Application LOGsentinel | le système en temps réel : simulateur, détection en deux couches, diagnostic, alertes expliquées, interface | [`systeme/`](systeme/) | en cours (6 tâches) |

## Où on en est (9 décembre 2026)

- Fait : étape 1, modèles HDFS_v1 entraînés et comparés ; étape 2, modèles HDFS_v3 entraînés et comparés.
- Fait : modèles retenus et figés pour le temps réel (détails dans [`hdfs_v1/temps_reel/README.md`](hdfs_v1/temps_reel/README.md)) :
  règles et DeepLog corrigé (couche 1, à chaque ligne), One-Class SVM sur sessions de 60 s (couche 2, F1 test 0,997),
  XGBoost v3 pour le diagnostic (F1 macro test 0,847, [`hdfs_v3/modele_final/`](hdfs_v3/modele_final/)).
- Fait : contrats communs ([`docs/contrats.md`](docs/contrats.md)) et squelette du système ([`systeme/`](systeme/)).
- En cours : construction du système, répartie en 6 tâches (document « LogSentinel Tâches de réalisation »).

## Organisation du dépôt

```
LOGsentinel/
  data/          données brutes (HDFS_v1, HDFS_v3_TraceBench), non suivies par Git ; voir data/readme.md
  hdfs_v1/       étape 1 : entraînement et choix des modèles sur HDFS_v1
  hdfs_v3/       étape 2 : diagnostic du type de panne sur les traces HDFS_v3
  docs/          contrats communs du système
  systeme/       étape 3 : l'application en temps réel (voir systeme/README.md)
  docker-compose.yml, .env.example : lancement du système
```

## Règles de travail

- Un dossier par membre dans chaque étape (`hdfs_v1/members/<prenom>/`).
- Les gros fichiers passent par le Drive « AI Project: LOGsentinel », pas par Git : un dossier par usage et par
  étape (`LOGsentinel donnees HDFS_v1`, `LOGsentinel donnees HDFS_v3`, `LOGsentinel modeles HDFS_v1`...).
- Un commit = une modification avec un rôle clair, et un message qui le dit.
- Personne ne modifie les fichiers communs (`evaluate.py`, les fichiers de données) sans prévenir le groupe.
- Un point d'équipe chaque semaine ; un membre bloqué plus d'un jour le dit tout de suite.
