# Contrats communs de LOGsentinel (CTR)

Ce fichier fixe tout ce que les pièces du système s'échangent. Chacun code sa tâche en respectant ces formats, sans attendre les autres. Une modification se fait seulement après l'avoir annoncée à l'équipe, et elle est notée dans le journal en bas du fichier.

Les mêmes formats existent en Python dans `systeme/commun/formats.py` et les champs des index dans `systeme/opensearch/index/`.

## 1. Vue d'ensemble

```
Simulateur (SIM) : écrit des lignes de log dans un dossier par nœud, envoie des spans au collecteur
Adaptateur (INF) : lit les lignes, les normalise, les indexe, les passe au cœur ; le collecteur indexe les spans
Cœur (DT1, DT2, ALE) : regroupe les blocs, détecte (couche 1 et 2), coordonne, diagnostique, explique
OpenSearch (INF) : garde tout
API et interface (UI) : lisent OpenSearch, affichent en direct, pilotent le simulateur
```

## 2. Dossiers, ports et réglages

Tout se règle dans `.env` (copie de `.env.example` à la racine).

| Élément | Valeur |
|---|---|
| Dossier des logs simulés | `systeme/donnees_simulees/logs/` |
| Un dossier par nœud | `namenode/`, `datanode-01/`, `datanode-02/`... |
| Nom des fichiers | `namenode/hdfs-namenode.log`, `datanode-01/hdfs-datanode.log` |
| Dossier des modèles | `systeme/modeles/` |
| OpenSearch | `http://localhost:9200` |
| OpenSearch Dashboards | `http://localhost:5601` |
| API (UI) | port 8000 |
| Interface React (UI) | port 5173 |
| Contrôle du simulateur (SIM) | port 8100 |
| Collecteur de spans (INF) | port 8200 |

Réglages fixes, à ne pas changer sans réentraîner :

| Réglage | Valeur | Pourquoi |
|---|---|---|
| X, fin de session | 60 s de silence pour le bloc, en temps du cluster | choisi sur val parmi 10 valeurs |
| DeepLog | fenêtre 10, top_k 5 | choisi sur val |
| Seuil One-Class SVM | celui stocké dans `ocsvm_sessions.joblib` | quantile 99,5 % de val_normal |

Réglages libres :

| Réglage | Valeur par défaut |
|---|---|
| Vitesse du simulateur | x10 |
| Nombre de DataNodes | 3 |
| Trace complète | span racine terminé, ou 10 s sans nouveau span |
| Recherche de la trace | 10 essais, 1 s entre deux essais |

Le temps du cluster est l'heure écrite dans les lignes. Le simulateur l'aligne sur l'heure actuelle et l'accélère selon la vitesse ; le cœur compte X avec cette heure-là, donc la vitesse ne change pas les sessions.

## 3. Ligne de log

Ligne écrite par le simulateur dans le fichier du nœud : le format de HDFS.log, plus le trace_id à la fin.

```
081109 203518 143 INFO dfs.DataNode$DataXceiver: Receiving block blk_-1608999687919862906 src: /10.250.19.102:54106 dest: /10.250.19.102:50010 trace_id=7B14C895409D3157
```

Les deux premiers champs sont la date et l'heure (`aammjj hhmmss`), déjà remplacées par l'heure simulée. Une ligne sans trace associée se termine par `trace_id=-`.

Ligne normalisée par l'adaptateur (index `logs` et message vers le cœur) :

```json
{
  "horodatage": "2026-12-09T14:32:05Z",
  "noeud_id": "datanode-01",
  "role": "datanode",
  "fichier": "datanode-01/hdfs-datanode.log",
  "niveau": "INFO",
  "composant": "dfs.DataNode$DataXceiver",
  "message": "Receiving block blk_-1608999687919862906 src: /10.250.19.102:54106 dest: /10.250.19.102:50010",
  "evenement": "E5",
  "block_ids": ["blk_-1608999687919862906"],
  "trace_id": "7B14C895409D3157"
}
```

- `evenement` : numéro du modèle de ligne dans `hdfs_v1/data/templates.csv` (E1 à E30), `null` si aucun ne correspond.
- `block_ids` : tous les `blk_` cités par la ligne ; une ligne compte pour chacun de ses blocs.
- `trace_id` : `null` si la ligne n'en a pas.

## 4. Span

Envoyé par le simulateur au collecteur (`POST http://localhost:8200/spans`, une liste de spans en JSON), puis indexé tel quel.

```json
{
  "trace_id": "7B14C895409D3157",
  "span_id": "DD3B7F7D2151A847",
  "parent_id": "49557B95768DAFA6",
  "operation": "getFileInfo",
  "role": "namenode",
  "agent": "Namenode",
  "machine": "namenode",
  "debut": "2026-12-09T14:32:05.120Z",
  "fin": "2026-12-09T14:32:05.121Z",
  "duree_ms": 0.75,
  "erreur": null,
  "titre_trace": "fs -copyToLocal"
}
```

- `parent_id` vaut `null` pour le span racine. La trace est complète quand le span racine a sa `fin`, ou après 10 s sans nouveau span.
- `erreur` : texte de l'erreur s'il y en a une (par exemple `connection refused`), sinon `null`.
- Les 90 caractéristiques de XGBoost se calculent à partir de ces spans avec le même code que `hdfs_v3/scripts/preparer_donnees.py` (DT2-05).

## 5. Session de bloc

Écrite par la couche 2 dans l'index `sessions` à chaque fin de session.

```json
{
  "session_id": "blk_-1608999687919862906#3",
  "block_id": "blk_-1608999687919862906",
  "numero": 3,
  "debut": "2026-12-09T14:30:01Z",
  "fin": "2026-12-09T14:31:10Z",
  "nb_lignes": 41,
  "compteurs": {"E3": 12, "E5": 3, "E9": 3, "E11": 3, "E22": 1, "E26": 3},
  "trace_ids": ["7B14C895409D3157"],
  "score": -0.21,
  "seuil": -0.95,
  "decision": "anormal",
  "alerte_id": "blk_-1608999687919862906"
}
```

`compteurs` est cumulé depuis le début du bloc (seuls les événements non nuls sont écrits). `decision` vaut `normal` ou `anormal`.

## 6. Détection

Une anomalie trouvée par une couche. Écrite dans l'index `detections` et envoyée au Coordinateur.

```json
{
  "detection_id": "a3f9c2",
  "horodatage": "2026-12-09T14:31:10Z",
  "block_id": "blk_-1608999687919862906",
  "session_numero": 3,
  "source": "ocsvm",
  "couleur": "rouge",
  "evenement": null,
  "score": -0.21,
  "seuil": -0.95,
  "details": {}
}
```

| source | couleur | quand | details |
|---|---|---|---|
| `regle_jamais_vu` | rouge | un événement jamais vu dans un bloc normal | `{"evenement": "E7"}` |
| `regle_maximum` | rouge | un compte dépasse le maximum normal | `{"evenement": "E5", "valeur": 13, "maximum": 12}` |
| `deeplog` | orange | l'événement n'est pas dans les 5 prévus | `{"evenement": "E7", "prevus": ["E5","E11","E9","E26","E3"]}` |
| `ocsvm` | rouge | la session est anormale | `{"session_id": "...#3"}` |

## 7. Alerte

Une alerte par bloc, dans l'index `alertes`, avec `alerte_id` égal au `block_id`. Créée à la première détection, mise à jour ensuite.

```json
{
  "alerte_id": "blk_-1608999687919862906",
  "block_id": "blk_-1608999687919862906",
  "cree_le": "2026-12-09T14:30:04Z",
  "mis_a_jour_le": "2026-12-09T14:31:12Z",
  "couleur": "rouge",
  "statut": "ouverte",
  "trace_id": "7B14C895409D3157",
  "nb_detections": 2,
  "derniere_detection": {"source": "ocsvm", "score": -0.21, "seuil": -0.95, "session_numero": 3},
  "diagnostic": {
    "statut": "ok",
    "type": "Proc_killDN",
    "confiance": 0.849,
    "second_type": "Sys_deadDN",
    "second_confiance": 0.142,
    "modele": "xgboost_v3"
  },
  "explication": {
    "etat": "prete",
    "texte": "Diagnostic : Proc_killDN, confiance élevée (85 %)...",
    "raisons_detection": [{"type": "jamais_vu", "evenement": "E7", "valeur": 1, "habituel": 0}],
    "raisons_diagnostic": [{"colonne": "err_11", "valeur": 1, "contribution": 2.42, "phrase": "l'erreur « connexion refusée » apparaît 1 fois"}],
    "hesitation": [{"colonne": "part_echecs", "valeur": 0.014, "contribution": -0.70, "phrase": "un seul échec, tard dans la trace"}],
    "fiche": {"sens": "Un processus DataNode a été arrêté brutalement.", "verifier": "Le service DataNode tourne-t-il encore ?"}
  },
  "historique": [
    {"detection_id": "a3f9c2", "horodatage": "2026-12-09T14:30:04Z", "source": "regle_jamais_vu", "couleur": "rouge", "resume": "E7 jamais vu en normal"},
    {"detection_id": "b4e8d1", "horodatage": "2026-12-09T14:31:10Z", "source": "ocsvm", "couleur": "rouge", "resume": "session 3 anormale"}
  ]
}
```

- `couleur` : `orange` tant que seule DeepLog a signalé le bloc, `rouge` dès qu'une règle ou le One-Class SVM le signale. Une alerte ne redescend jamais de rouge à orange.
- `statut` : `ouverte`, `vue` ou `resolue` (changé par l'utilisateur depuis l'interface).
- `diagnostic.statut` : `en_attente`, `ok`, `sans_trace` (aucun trace_id dans les lignes du bloc), `trace_introuvable` (10 essais sans trace), `trace_incomplete` (trace reçue mais pas finie : aucun diagnostic du type de panne n'est lancé), `erreur_modele`, `incertain` (confiance sous 50 %). Pas de diagnostic tant que l'alerte est orange ; `en_attente` est alors le placeholder imposé par le schéma, sans inférence lancée.
- `explication.etat` : `en_attente` pendant le diagnostic, puis `prete`. Le texte des couches 1 et 2 est écrit tout de suite.

## 8. Index OpenSearch

Préfixe `logsentinel-` : `logsentinel-logs`, `-spans`, `-traces`, `-sessions`, `-detections`, `-alertes`, `-noeuds`. Champs détaillés dans `systeme/opensearch/index/*.json`, création avec `python systeme/opensearch/creer_index.py`.

| Index | Un document | Clé | Écrit par |
|---|---|---|---|
| logs | une ligne normalisée | aucune | INF |
| spans | un span | span_id | INF (collecteur) |
| traces | une trace complète et ses 90 caractéristiques | trace_id | ALE (via DT2) |
| sessions | une session de bloc | session_id | DT2 |
| detections | une détection | detection_id | DT1, DT2 |
| alertes | un bloc à problème | alerte_id (= block_id) | ALE |
| noeuds | un nœud simulé | noeud_id | INF |

Liens : `logs.block_ids` vers `sessions.block_id` ; `logs.trace_id` = `spans.trace_id` = `traces.trace_id` ; `detections.block_id` et `sessions.alerte_id` vers `alertes.alerte_id`.

## 9. Échanges dans le cœur

Le cœur est un seul programme Python (`systeme/coeur/main.py`) avec des files d'attente internes. Chaque module expose ces fonctions :

| Module | Tâche | Reçoit | Renvoie |
|---|---|---|---|
| `regroupeur.py` | DT1 | une ligne normalisée | l'état du bloc ; la liste des blocs silencieux depuis X |
| `couche1.py` | DT1 | une ligne et l'état du bloc | 0, 1 ou plusieurs détections |
| `couche2.py` | DT2 | un bloc silencieux | la session et une détection si anormale |
| `diagnostiqueur.py` | DT2 | les spans d'une trace | les 90 caractéristiques, puis le diagnostic |
| `coordinateur.py` | ALE | une détection | l'alerte créée ou mise à jour |
| `explicateur.py` | ALE | une alerte, ses détections, son diagnostic | la partie `explication` |

## 10. API et WebSocket

| Méthode et route | Rôle |
|---|---|
| `GET /alertes?couleur=&statut=&type=&limite=` | liste, la plus récemment mise à jour en premier ; `statut` accepte plusieurs valeurs (`ouverte,vue`) |
| `GET /alertes/{id}` | une alerte complète |
| `PATCH /alertes/{id}` | changer le statut : `{"statut": "vue"}` |
| `GET /alertes/{id}/logs` | les lignes de log du bloc, dans l'ordre ; une ligne qui a déclenché une détection porte `detection` |
| `GET /alertes/{id}/trace` | `{"trace_id", "trace", "spans"}` : la trace liée (ou `null`) et ses spans dans l'ordre |
| `GET /noeuds` | état des nœuds, avec `lignes_par_seconde` (dernière minute) et `activite` (lignes par seconde, 20 tranches de 30 s) |
| `GET /logs?noeud=&niveau=&apres=&detections=&limite=` | dernières lignes arrivées, les plus récentes en premier, avec `detection` si elles en ont déclenché une |
| `GET /stats` | chiffres du tableau de bord (voir ci-dessous) |
| `GET /sante` | état des composants : OpenSearch, collecteur, simulateur, dernière ligne reçue, nombre de documents à chaque étape, fichiers des modèles |
| `GET /modeles` | les modèles figés et leurs scores sur test, lus dans `hdfs_v1/temps_reel/resultats/` et `hdfs_v3/modele_final/` |
| `GET /demo/etat` | état du simulateur, relayé : `{"en_marche": true, "vitesse": 10, "nb_datanodes": 3, "heure_cluster": "2026-12-09T14:32:05Z"}` |
| `POST /demo/demarrer`, `/demo/pause`, `/demo/reinitialiser` | contrôle, relayé au simulateur |
| `POST /demo/vitesse` | `{"vitesse": 100}` |
| `POST /demo/noeuds` | `{"nombre": 4}` |
| `POST /demo/injecter` | `{"type_panne": "Proc_killDN", "nombre": 3}` |
| `POST /demo/arreter_noeud` | `{"noeud_id": "datanode-02"}` |

`GET /stats` renvoie `lignes_par_seconde`, `alertes_rouges` et `alertes_orange` (non résolues), `alertes_resolues`, `noeuds_actifs`, `noeuds_total`, `datanodes_total`, `sessions_notees`, `debit` (lignes par seconde sur 10 minutes, par tranches de 30 s, heure réelle d'arrivée), `detections_par_minute` (`deeplog`, `regles`, `ocsvm` sur les 12 dernières minutes du cluster, calées sur la dernière détection) et `types_panne` (diagnostics faits, par type).

Une détection sur une ligne : `{"source": "regle_jamais_vu", "couleur": "rouge", "resume": "Règle : E7 jamais vu"}`, quand une détection du même bloc porte le même événement.

L'heure du cluster est accélérée par le simulateur : l'API ne la compare jamais à l'heure de la machine. Les débits en direct utilisent `ingere_le`.

WebSocket `ws://localhost:8000/ws` : messages `{"type": ..., "donnees": ...}` avec `type` parmi `detection`, `alerte` (alerte créée ou mise à jour, objet complet), `lignes` (les dernières lignes arrivées, 50 au plus par envoi, les plus récentes en premier, comme `GET /logs`), `noeuds` (comme `GET /noeuds`, toutes les 2 s), `stats` (comme `GET /stats`, toutes les 2 s). L'API regarde OpenSearch chaque seconde tant qu'un navigateur est connecté ; à la connexion, l'historique n'est pas renvoyé : l'interface le lit par les routes REST.

Écrans de l'interface (port 5173, l'interface appelle l'API sous `/api/...`) : `/` tableau de bord, `/flux` lignes en direct, `/noeuds` nœuds du cluster, `/alertes` liste, `/alertes/{id}` détail d'une alerte, `/demo` démo et contrôle, `/sante` santé du système, `/modeles` modèles et résultats. Chaque écran n'utilise que les routes ci-dessus et les champs des parties 3 à 7.

Le simulateur expose les mêmes routes `/demo/...` sur le port 8100 ; l'API les relaie. L'API vérifie les valeurs avant de relayer (vitesse positive, 1 à 20 DataNodes, type de panne parmi les 11, 1 à 50 blocs) et répond 503 « Simulateur injoignable » si le simulateur ne répond pas.

## 11. Modèles et fichiers de référence

| Fichier | Où | Utilisé par |
|---|---|---|
| `ocsvm_sessions.joblib` | Drive, à copier dans `systeme/modeles/` | DT2 |
| `deeplog.pt` | Drive, à copier dans `systeme/modeles/` | DT1 |
| `deeplog.json` | Git, `systeme/modeles/` | DT1 |
| `xgboost_v3.joblib` | Drive, à copier dans `systeme/modeles/` | DT2, ALE |
| `regles_couche1.json` | Git, `systeme/modeles/` | DT1 |
| `references_explication.json` | Git, `systeme/modeles/` | ALE |
| `fiches.json` | à écrire (DT1-06), `systeme/modeles/` | ALE |

## 12. Ce que rejoue le simulateur

- Les lignes de la partie test de HDFS.log (`data/HDFS_v1.zip`), dans l'ordre et avec les écarts de temps d'origine. La liste des blocs de test vient de `hdfs_v1/data/counts.parquet` (colonne `split`).
- Les traces anormales de TraceBench (`data/HDFS_v3_TraceBench.zip`) pour les sessions anormales : une trace par session, du type de panne choisi.
- Le lien entre un bloc et une trace est simulé : les deux jeux viennent de clusters différents. Les sessions normales ont un trace_id dans leurs lignes mais aucune trace stockée.
- Les IP réelles des DataNodes sont réparties sur les N nœuds simulés, toujours de la même façon (la même IP va toujours au même nœud).

## Journal des modifications

- 9 décembre 2026 : première version.
- 1er janvier 2027 : routes de l'API complétées pour l'interface (UI-01) : `GET /logs`, `GET /modeles`, champs de `/stats`, `/noeuds` et `/sante` ; `statut` multiple dans `GET /alertes`.
- 1er janvier 2027 : message `lignes` dans le WebSocket (UI-02).
- 1er janvier 2027 : route `GET /demo/etat` (le simulateur la fournit) et vérification des valeurs par l'API (UI-03).
- 1er janvier 2027 : écrans et adresses de l'interface (UI-04) ; l'interface est servie par nginx dans Docker, port 5173.
- 1er janvier 2027 : écran Démo (UI-07) limité aux commandes de la partie 10 ; la part de blocs anormaux et le choix du nœud cible de la maquette sont retirés, le simulateur ne les reçoit pas.
- 1er janvier 2027 : ALE ajoute detection_id aux entrées d’historique afin de garantir l’idempotence.
- 2 janvier 2027 : le contrat précise que `trace_incomplete` indique une trace incomplète sans diagnostic de panne, conformément au comportement d’ALE.
