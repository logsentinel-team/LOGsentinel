# Le système LOGsentinel en temps réel

Le code de l'application : simulateur, entrée des données, cœur de détection, API et interface. La recherche et l'entraînement des modèles restent dans `hdfs_v1/` et `hdfs_v3/`.

Avant de coder : lire `docs/contrats.md` (formats communs) et le document « LogSentinel Tâches de réalisation ».

## Qui travaille où

| Dossier | Tâche |
|---|---|
| `commun/` | formats et réglages communs (CTR, déjà prêts) |
| `simulateur/` | SIM |
| `adaptateur/`, `opensearch/`, `Dockerfile`, `docker-compose.yml` | INF |
| `coeur/main.py` | INF (lancement du cœur et branchement des modules) |
| `coeur/regroupeur.py`, `coeur/couche1.py` | DT1 |
| `coeur/couche2.py`, `coeur/diagnostiqueur.py` | DT2 |
| `coeur/coordinateur.py`, `coeur/explicateur.py` | ALE |
| `api/`, `interface/` | UI |
| `modeles/` | fichiers des modèles (voir son README) |
| `donnees_simulees/` | logs écrits par le simulateur (hors Git) |

Chacun touche seulement à ses fichiers. Un changement dans `commun/` ou `docs/contrats.md` s'annonce à l'équipe.

## Ce qui est prêt (tâche INF)

| Pièce | Fichier | Ce qu'elle fait |
|---|---|---|
| Index | `opensearch/creer_index.py`, `opensearch/index/*.json` | crée les 7 index `logsentinel-*` ; OpenSearch refuse d'en créer un tout seul |
| Analyse d'une ligne | `adaptateur/analyse.py` | `analyser(ligne_brute, noeud_id, fichier)` renvoie une `Ligne` du contrat (événement E1 à E29, block_ids, trace_id) |
| Suivi des logs | `adaptateur/adaptateur.py` | lit toutes les 0,2 s ce qui est ajouté dans `donnees_simulees/logs/<nœud>/*.log`, sans doublon après un redémarrage |
| Ingestion | `adaptateur/ingestion.py` | indexe les lignes dans `logs`, met à jour `noeuds`, puis les passe au cœur par une file interne |
| Collecteur de spans | `adaptateur/collecteur.py` | `POST /spans` sur le port 8200, écrit dans `spans` (422 si un span est mal formé, 503 si OpenSearch est absent) |
| Cœur | `coeur/main.py` | lance l'adaptateur dans un fil et reçoit chaque `Ligne`, déjà indexée |

Chaque pièce a son test : `python systeme/adaptateur/valider_analyse.py`, `tester_suivi.py`, `tester_ingestion.py`,
`tester_collecteur.py`, `python systeme/opensearch/tester_index.py`, et pour tout le lancement
`python systeme/verifier_lancement.py`.

## Brancher son module

- **DT1 et DT2** : dans `coeur/main.py`, chaque élément de `file_lignes` est un objet `Ligne` (`commun/formats.py`),
  déjà écrit dans l'index `logs`. Les endroits où brancher le Regroupeur, la couche 1 et la vérification des
  blocs silencieux sont indiqués en commentaire.
- **SIM** : écrire les lignes dans `donnees_simulees/logs/<nœud>/hdfs-<rôle>.log` ; envoyer les spans en
  `POST` sur `URL_COLLECTEUR` (`http://localhost:8200` sur le PC, `http://collecteur:8200` dans Docker) et
  réessayer en cas de réponse 503. À la remise à zéro, vider ou supprimer les fichiers de logs.
- **UI** : l'API relaie les routes `/demo` vers `URL_SIMULATEUR`. L'interface est dans le lancement normal
  (port 5173) ; voir `interface/README.md`.
- **SIM** : quand le simulateur est prêt, retirer la ligne `profiles: ["a_venir"]` de son service dans
  `docker-compose.yml`.

## Démarrer

### Tout le système dans Docker (conseillé)

Depuis la racine du dépôt :

```
copy .env.example .env                       (Windows ; cp sous Linux ou Git Bash)
docker compose up -d --build                 première fois : 5 à 15 minutes
python systeme/verifier_lancement.py         vérifie tout de bout en bout
```

Ce qui démarre, dans l'ordre : OpenSearch (:9200) et Dashboards (:5601), puis `init-index` qui crée les index
et s'arrête (« Exited (0) » est normal), puis le collecteur (:8200), le cœur (avec l'adaptateur) et l'API (:8000).

Tous les services Python utilisent la même image (`Dockerfile`), qui ne contient que les bibliothèques : le code
du dépôt est monté dans `/app`. Après une modification du code, `docker compose restart <service>` suffit ; on
reconstruit (`--build`) seulement quand `requirements.txt` change.

Dans Docker, les services se joignent par leur nom (`opensearch:9200`, `collecteur:8200`, `simulateur:8100`) ;
sur le PC, par `localhost`. Le `.env` garde les adresses du PC, `docker-compose.yml` les remplace pour les conteneurs.

### Travailler sur son module en dehors de Docker

Pour lancer et déboguer son propre code sur le PC, avec OpenSearch dans Docker :

```
docker compose up -d opensearch dashboards init-index
python -m venv .venv
.venv\Scripts\activate                       (Windows ; source .venv/bin/activate sinon)
pip install -r systeme/requirements.txt
pip install torch --index-url https://download.pytorch.org/whl/cpu
```

Dans VS Code, choisir l'interpréteur `.venv` de la racine (Ctrl+Shift+P, « Python: Select Interpreter »),
pas celui de `hdfs_v3/`.

Attention : un seul adaptateur à la fois. Si le cœur tourne dans Docker, ne pas lancer `ingestion.py` ou
`coeur/main.py` sur le PC en même temps (`docker compose stop coeur` d'abord), sinon les lignes sont indexées deux fois.

### Modèles

Télécharger les modèles du Drive dans `modeles/` (`ocsvm_sessions.joblib`, `deeplog.pt`, `xgboost_v3.joblib`) ;
ils ne sont pas dans Git. Voir `modeles/README.md`.

### Bon à savoir

- Après un démarrage, OpenSearch met 30 à 60 secondes à répondre : attendre « (healthy) » dans `docker compose ps`.
- `docker compose down -v` efface toutes les données d'OpenSearch ; les index sont recréés au prochain `up`.
- Pour explorer les données : Dashboards, menu Discover, motif d'index `logsentinel-*`, champ de temps `ingere_le`.