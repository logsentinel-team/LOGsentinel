# Vérifie les 7 index avec les exemples de docs/contrats.md (INF-02).
# Utilisation, depuis la racine du dépôt :  python systeme/opensearch/tester_index.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from opensearchpy import OpenSearch
from systeme.commun.config import CONFIG, index

BLOC = "blk_-1608999687919862906"
TRACE = "7B14C895409D3157"

EXEMPLES = {
    "logs": (None, {
        "horodatage": "2026-12-09T14:32:05Z", "noeud_id": "datanode-01", "role": "datanode",
        "fichier": "datanode-01/hdfs-datanode.log", "niveau": "INFO",
        "composant": "dfs.DataNode$DataXceiver",
        "message": f"Receiving block {BLOC} src: /10.250.19.102:54106 dest: /10.250.19.102:50010",
        "evenement": "E5", "block_ids": [BLOC], "trace_id": TRACE,
        "ingere_le": "2026-12-09T14:32:05.300Z"}),
    "spans": ("TEST_SPAN", {
        "trace_id": TRACE, "span_id": "TEST_SPAN", "parent_id": None, "operation": "getFileInfo",
        "role": "namenode", "agent": "Namenode", "machine": "namenode",
        "debut": "2026-12-09T14:32:05.120Z", "fin": "2026-12-09T14:32:05.121Z",
        "duree_ms": 0.75, "erreur": None, "titre_trace": "fs -copyToLocal"}),
    "traces": (TRACE, {
        "trace_id": TRACE, "titre": "fs -copyToLocal", "debut": "2026-12-09T14:32:05Z",
        "fin": "2026-12-09T14:32:18Z", "nb_spans": 69, "statut": "complete",
        "caracteristiques": {"err_11": 1, "duree_max_es": 6.7}}),
    "sessions": (f"{BLOC}#3", {
        "session_id": f"{BLOC}#3", "block_id": BLOC, "numero": 3,
        "debut": "2026-12-09T14:30:01Z", "fin": "2026-12-09T14:31:10Z", "nb_lignes": 41,
        "compteurs": {"E3": 12, "E5": 3, "E9": 3}, "trace_ids": [TRACE],
        "score": -0.21, "seuil": -0.95, "decision": "anormal", "alerte_id": BLOC}),
    "detections": ("TEST_DET", {
        "detection_id": "TEST_DET", "horodatage": "2026-12-09T14:31:10Z", "block_id": BLOC,
        "session_numero": 3, "source": "ocsvm", "couleur": "rouge", "evenement": None,
        "score": -0.21, "seuil": -0.95, "details": {"session_id": f"{BLOC}#3"}}),
    "alertes": (BLOC, {
        "alerte_id": BLOC, "block_id": BLOC, "cree_le": "2026-12-09T14:30:04Z",
        "mis_a_jour_le": "2026-12-09T14:31:12Z", "couleur": "rouge", "statut": "ouverte",
        "trace_id": TRACE, "nb_detections": 2,
        "derniere_detection": {"source": "ocsvm", "score": -0.21, "seuil": -0.95, "session_numero": 3},
        "diagnostic": {"statut": "ok", "type": "Proc_killDN", "confiance": 0.849,
                       "second_type": "Sys_deadDN", "second_confiance": 0.142, "modele": "xgboost_v3"},
        "explication": {"etat": "prete", "texte": "Diagnostic : Proc_killDN, confiance élevée (85 %)",
                        "raisons_detection": [{"type": "jamais_vu", "evenement": "E7"}],
                        "raisons_diagnostic": [], "hesitation": [],
                        "fiche": {"sens": "...", "verifier": "..."}},
        "historique": [{"horodatage": "2026-12-09T14:30:04Z", "source": "regle_jamais_vu"}]}),
    "noeuds": ("datanode-01", {
        "noeud_id": "datanode-01", "role": "datanode", "ip": "10.250.10.6",
        "dossier": "datanode-01", "etat": "actif",
        "derniere_ligne_le": "2026-12-09T14:32:05Z", "nb_lignes": 1240}),
}


def main():
    client = OpenSearch(CONFIG["OPENSEARCH_URL"])
    ok = True
    for nom, (doc_id, doc) in EXEMPLES.items():
        idx = index(nom)
        reponse = client.index(index=idx, id=doc_id, body=doc, refresh=True)
        trouve = client.search(index=idx, body={"query": {"term": {"_id": reponse["_id"]}}})
        n = trouve["hits"]["total"]["value"]
        print(f"{idx:28} écrit et retrouvé : {'oui' if n == 1 else 'NON'}")
        ok &= n == 1
        client.delete(index=idx, id=reponse["_id"], refresh=True)

    # Une recherche comme celles du cœur et de l'API : les lignes d'un bloc
    client.index(index=index("logs"), body=EXEMPLES["logs"][1], refresh=True)
    r = client.search(index=index("logs"), body={"query": {"term": {"block_ids": BLOC}}})
    print(f"recherche des lignes du bloc : {r['hits']['total']['value']} trouvée(s)")
    client.delete_by_query(index=index("logs"), body={"query": {"term": {"block_ids": BLOC}}}, refresh=True)

    print("Tout est bon" if ok else "Un index pose problème")


if __name__ == "__main__":
    main()