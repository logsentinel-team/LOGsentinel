"""Données de démonstration pour développer et montrer l'interface avant que le simulateur et le cœur soient finis.

Écrit dans OpenSearch des documents au format exact de docs/contrats.md : nœuds, lignes (analysées par le vrai
adaptateur), sessions, détections, alertes (chaque statut de diagnostic, explications complètes), traces et spans.
Rien d'autre n'est touché ; --effacer retire exactement ces documents.

Utilisation, depuis la racine du dépôt (OpenSearch lancé, index créés) :
    python outils/donnees_demo.py            écrit les données
    python outils/donnees_demo.py --effacer  les retire
"""
import argparse
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from systeme.adaptateur.analyse import analyser
from systeme.commun.config import index

NOEUDS = {"namenode": "10.251.111.209", "datanode-01": "10.250.10.6",
          "datanode-02": "10.250.14.224", "datanode-03": "10.251.74.79"}
IP_DATANODES = [NOEUDS["datanode-01"], NOEUDS["datanode-02"], NOEUDS["datanode-03"]]
PREFIXE_TRACE = "D3M0"

# Modèles de lignes HDFS réelles (hdfs_v1/data/templates.csv), {b} = bloc, {ip} et {ip2} = DataNodes
LIGNES = {
    "E22": "35 INFO dfs.FSNamesystem: BLOCK* NameSystem.allocateBlock: /user/root/rand/_temporary/part-00{n}. {b}",
    "E5": "143 INFO dfs.DataNode$DataXceiver: Receiving block {b} src: /{ip2}:54106 dest: /{ip}:50010",
    "E11": "145 INFO dfs.DataNode$PacketResponder: PacketResponder {n1} for block {b} terminating",
    "E9": "145 INFO dfs.DataNode$PacketResponder: Received block {b} of size 67108864 from /{ip2}",
    "E26": "29 INFO dfs.FSNamesystem: BLOCK* NameSystem.addStoredBlock: blockMap updated: {ip}:50010 is added to {b} size 67108864",
    "E3": "147 INFO dfs.DataNode$DataXceiver: {ip}:50010 Served block {b} to /{ip2}",
    "E2": "151 INFO dfs.DataBlockScanner: Verification succeeded for {b}",
    "E7": "152 INFO dfs.DataNode$DataXceiver: writeBlock {b} received exception java.io.IOException: Connection reset by peer",
    "E4": "153 WARN dfs.DataNode$DataXceiver: {ip}:50010:Got exception while serving {b} to /{ip2}:",
    "E21": "19 INFO dfs.FSDataset: Deleting block {b} file /mnt/hadoop/dfs/data/current/subdir7/{b}",
    "E23": "28 INFO dfs.FSNamesystem: BLOCK* NameSystem.delete: {b} is added to invalidSet of {ip}:50010",
}
NORMAL = ["E22", "E5", "E5", "E5", "E11", "E11", "E9", "E9", "E11", "E9", "E26", "E26", "E26"]

FICHES = {
    "Proc_killDN": {"sens": "Un processus DataNode a été arrêté brutalement. La machine répond encore, mais plus aucun "
                            "programme n'écoute sur le port : les connexions sont refusées.",
                    "verifier": "Le service DataNode tourne-t-il encore sur la machine ? Consulter ses journaux au moment de l'alerte."},
    "Data_cutMeta": {"sens": "Le fichier de métadonnées d'un bloc a été tronqué : le bloc existe mais sa somme de contrôle "
                             "ne peut plus être lue en entier.",
                     "verifier": "Comparer la taille du fichier .meta du bloc avec celle des autres répliques."},
    "Sys_deadDN": {"sens": "La machine d'un DataNode ne répond plus du tout : ni le programme, ni le système.",
                   "verifier": "La machine répond-elle au ping ? Vérifier l'alimentation et le réseau du nœud."},
    "Data_corruptBlk": {"sens": "Le contenu d'un bloc a été modifié sur le disque : sa somme de contrôle ne correspond plus.",
                        "verifier": "Lancer une vérification du bloc (fsck) et remplacer la réplique abîmée."},
    "Net_disconnectDN": {"sens": "Un DataNode a perdu le réseau : il tourne encore mais ne joint plus le NameNode ni les autres nœuds.",
                         "verifier": "Vérifier la carte réseau et le câble du nœud, puis les journaux du commutateur."},
}

# Une entrée par alerte : ce qui la rend différente des autres
ALERTES = [
    {"bloc": "blk_-7217309400305256285", "couleur": "rouge", "statut": "ouverte", "il_y_a_min": 0.4,
     "evenements": NORMAL[:6] + ["E7", "E4"], "diag": ("ok", "Proc_killDN", 0.849, "Sys_deadDN", 0.142)},
    {"bloc": "blk_3301744291187044011", "couleur": "rouge", "statut": "vue", "il_y_a_min": 1.5,
     "evenements": NORMAL + ["E4", "E4"], "diag": ("ok", "Data_cutMeta", 0.712, "Data_corruptMeta", 0.201)},
    {"bloc": "blk_-9023318820013507455", "couleur": "rouge", "statut": "ouverte", "il_y_a_min": 0.1,
     "evenements": NORMAL[:5] + ["E7"], "diag": ("en_attente",)},
    {"bloc": "blk_4821190387712266034", "couleur": "rouge", "statut": "ouverte", "il_y_a_min": 3,
     "evenements": NORMAL[:8] + ["E4", "E7"], "diag": ("trace_introuvable",)},
    {"bloc": "blk_-2873341928104553102", "couleur": "rouge", "statut": "ouverte", "il_y_a_min": 5,
     "evenements": NORMAL[:7] + ["E4"], "diag": ("incertain", "Sys_deadDN", 0.41, "Proc_killDN", 0.38)},
    {"bloc": "blk_6619038271145920088", "couleur": "rouge", "statut": "ouverte", "il_y_a_min": 6,
     "evenements": NORMAL[:9] + ["E7"], "diag": ("sans_trace",), "sans_trace": True},
    {"bloc": "blk_5121090087731664120", "couleur": "orange", "statut": "ouverte", "il_y_a_min": 0.3,
     "evenements": ["E22", "E5", "E5", "E11", "E3", "E11"], "diag": ("en_attente",)},
    {"bloc": "blk_-3390218874410932761", "couleur": "orange", "statut": "ouverte", "il_y_a_min": 2,
     "evenements": ["E22", "E5", "E9", "E5", "E3", "E3"], "diag": ("en_attente",)},
    {"bloc": "blk_1184920033718204455", "couleur": "orange", "statut": "vue", "il_y_a_min": 7,
     "evenements": ["E22", "E5", "E5", "E26", "E3"], "diag": ("en_attente",)},
    {"bloc": "blk_-6601728839102047731", "couleur": "rouge", "statut": "resolue", "il_y_a_min": 9,
     "evenements": NORMAL + ["E2", "E4"], "diag": ("ok", "Data_corruptBlk", 0.962, "Data_cutBlk", 0.021)},
    {"bloc": "blk_7730192847561209934", "couleur": "rouge", "statut": "resolue", "il_y_a_min": 10,
     "evenements": NORMAL[:6] + ["E4", "E7"], "diag": ("ok", "Net_disconnectDN", 0.774, "Proc_suspendDN", 0.118)},
]

RAISONS_DIAGNOSTIC = {
    "Proc_killDN": ([("err_11", 1, 2.42, "l'erreur « connexion refusée » apparaît 1 fois"),
                     ("duree_max_es", 6.7, 0.22, "l'étape la plus longue a duré 6,7 s"),
                     ("err_01", 0, 0.13, "aucune erreur de lecture de bloc")],
                    [("pos_premier_echec", 0.81, -0.74, "un seul échec, tard dans la trace (81 %)"),
                     ("part_echecs", 0.014, -0.70, "seulement 1 % des étapes ont échoué")]),
    "Data_cutMeta": ([("err_05", 2, 1.87, "l'erreur « somme de contrôle illisible » apparaît 2 fois"),
                      ("nb_lectures_meta", 3, 0.64, "3 lectures du fichier de métadonnées")],
                     [("err_02", 0, -0.51, "aucune erreur « bloc introuvable », proche de Data_corruptMeta")]),
    "Sys_deadDN": ([("part_echecs", 0.32, 0.88, "32 % des étapes ont échoué"),
                    ("duree_max_es", 30.2, 0.61, "une étape a attendu 30 s sans réponse")],
                   [("err_11", 1, -0.79, "l'erreur « connexion refusée » fait penser à Proc_killDN")]),
    "Data_corruptBlk": ([("err_04", 3, 3.10, "l'erreur « somme de contrôle fausse » apparaît 3 fois")], []),
    "Net_disconnectDN": ([("err_09", 2, 1.55, "l'erreur « délai réseau dépassé » apparaît 2 fois"),
                          ("duree_max_es", 20.0, 0.47, "une étape a duré 20 s")],
                         [("part_echecs", 0.05, -0.33, "peu d'étapes en échec")]),
}


def iso(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def ligne_brute(moment, evenement, bloc, n, trace_id):
    ip = IP_DATANODES[n % 3]
    ip2 = IP_DATANODES[(n + 1) % 3]
    texte = LIGNES[evenement].format(b=bloc, ip=ip, ip2=ip2, n=f"{n % 100:02d}", n1=n % 3)
    composant = texte.split(" ", 3)[2]
    noeud = "namenode" if composant.startswith("dfs.FSNamesystem") else \
        [k for k, v in NOEUDS.items() if v == ip][0]
    return f"{moment:%y%m%d %H%M%S} {texte} trace_id={trace_id or '-'}", noeud


def lignes_du_bloc(bloc, evenements, fin, pas_s, trace_id, rang):
    docs = []
    for i, evenement in enumerate(evenements):
        moment = fin - timedelta(seconds=pas_s * (len(evenements) - 1 - i))
        brute, noeud = ligne_brute(moment, evenement, bloc, rang + i, trace_id)
        role = "namenode" if noeud == "namenode" else "datanode"
        fichier = f"{noeud}/hdfs-{role}.log"
        doc = analyser(brute, noeud, fichier).vers_dict()
        doc["ingere_le"] = iso(moment + timedelta(milliseconds=300))
        docs.append(doc)
    return docs


def spans_de_trace(trace_id, debut, erreur, nb=12):
    operations = ["getFileInfo", "create", "addBlock", "writeBlock", "writeBlock", "writeBlock",
                  "blockReceived", "complete", "getBlockLocations", "readBlock", "readBlock", "close"]
    spans, t = [], debut
    racine = f"{trace_id}00"
    for i in range(nb):
        duree = 0.4 + (i % 4) * 0.9 if i else 0
        span_id = racine if i == 0 else f"{trace_id}{i:02d}"
        fin = t + timedelta(seconds=duree)
        spans.append({"trace_id": trace_id, "span_id": span_id, "parent_id": None if i == 0 else racine,
                      "operation": "fs -copyToLocal" if i == 0 else operations[i], "role": "namenode" if i < 3 else "datanode",
                      "agent": "Namenode" if i < 3 else "Datanode", "machine": "namenode" if i < 3 else "datanode-0%d" % (i % 3 + 1),
                      "debut": iso(t), "fin": iso(fin), "duree_ms": round(duree * 1000, 2),
                      "erreur": erreur if erreur and i == nb - 3 else None, "titre_trace": "fs -copyToLocal",
                      "ingere_le": iso(fin)})
        t = fin
    spans[0]["fin"] = iso(t)
    spans[0]["duree_ms"] = round((t - debut).total_seconds() * 1000, 2)
    return spans


def generer(maintenant=None):
    """Tous les documents, par index : {nom d'index court: [(id, document), ...]}."""
    maintenant = maintenant or datetime.now(timezone.utc)
    rng = random.Random(7)
    docs = {nom: [] for nom in ("noeuds", "logs", "sessions", "detections", "alertes", "traces", "spans")}

    # Lignes normales des 10 dernières minutes (le datanode-03 se tait depuis 2 minutes)
    rang = 0
    for k in range(60):
        bloc = f"blk_{rng.choice(['-', ''])}{rng.randrange(10**17, 10**18)}"
        fin = maintenant - timedelta(seconds=rng.uniform(5, 590))
        for doc in lignes_du_bloc(bloc, NORMAL, fin, 2, f"{PREFIXE_TRACE}{k:012X}", rang):
            docs["logs"].append((None, doc))
        rang += len(NORMAL)
        docs["sessions"].append((f"{bloc}#1", {
            "session_id": f"{bloc}#1", "block_id": bloc, "numero": 1, "debut": iso(fin - timedelta(seconds=24)),
            "fin": iso(fin + timedelta(seconds=60)), "nb_lignes": len(NORMAL),
            "compteurs": {"E22": 1, "E5": 3, "E11": 3, "E9": 3, "E26": 3}, "trace_ids": [f"{PREFIXE_TRACE}{k:012X}"],
            "score": round(rng.uniform(0.1, 1.4), 3), "seuil": -0.95, "decision": "normal", "alerte_id": None}))

    for numero, a in enumerate(ALERTES):
        bloc = a["bloc"]
        cree = maintenant - timedelta(minutes=a["il_y_a_min"])
        trace_id = None if a.get("sans_trace") else f"{PREFIXE_TRACE}A{numero:011X}"
        lignes = lignes_du_bloc(bloc, a["evenements"], cree, 1.5, trace_id, 1000 + numero * 20)
        docs["logs"] += [(None, d) for d in lignes]

        # Détections : couche 1 sur la ligne anormale, couche 2 à la fin de la session pour les rouges
        detections, historique = [], []
        premiere_anormale = next((d for d in lignes if d["evenement"] in ("E7", "E4")), lignes[-1])
        if a["couleur"] == "orange":
            det = {"source": "deeplog", "couleur": "orange", "evenement": lignes[-2]["evenement"], "score": None,
                   "seuil": None, "details": {"evenement": lignes[-2]["evenement"], "prevus": ["E11", "E9", "E26", "E5", "E3"]}}
            detections.append((lignes[-2]["horodatage"], det, f"{lignes[-2]['evenement']} hors des 5 prévus"))
        else:
            ev = premiere_anormale["evenement"]
            regle = "regle_jamais_vu" if ev == "E7" else "regle_maximum"
            details = {"evenement": ev} if ev == "E7" else {"evenement": ev, "valeur": 2, "maximum": 1}
            detections.append((premiere_anormale["horodatage"],
                               {"source": regle, "couleur": "rouge", "evenement": ev, "score": None, "seuil": None,
                                "details": details},
                               f"{ev} jamais vu en normal" if ev == "E7" else f"{ev} au-dessus du maximum normal"))
            detections.append((premiere_anormale["horodatage"],
                               {"source": "deeplog", "couleur": "orange", "evenement": ev, "score": None, "seuil": None,
                                "details": {"evenement": ev, "prevus": ["E5", "E11", "E9", "E26", "E3"]}},
                               f"{ev} hors des 5 prévus"))
            fin_session = iso(cree + timedelta(seconds=62))
            detections.append((fin_session, {"source": "ocsvm", "couleur": "rouge", "evenement": None, "score": -0.21,
                                             "seuil": -0.95, "details": {"session_id": f"{bloc}#1"}},
                               "session 1 anormale"))
            docs["sessions"].append((f"{bloc}#1", {
                "session_id": f"{bloc}#1", "block_id": bloc, "numero": 1, "debut": lignes[0]["horodatage"],
                "fin": fin_session, "nb_lignes": len(lignes),
                "compteurs": {e: a["evenements"].count(e) for e in sorted(set(a["evenements"]))},
                "trace_ids": [trace_id] if trace_id else [], "score": -0.21, "seuil": -0.95,
                "decision": "anormal", "alerte_id": bloc}))
        for j, (moment, det, resume) in enumerate(detections):
            det_id = f"demo{numero:02d}{j}"
            docs["detections"].append((det_id, {"detection_id": det_id, "horodatage": moment, "block_id": bloc,
                                                "session_numero": 1, **det}))
            historique.append({"horodatage": moment, "source": det["source"], "couleur": det["couleur"], "resume": resume})

        derniere = detections[-1]
        diag = a["diag"]
        statut_diag = diag[0]
        diagnostic = {"statut": statut_diag, "type": None, "confiance": None, "second_type": None,
                      "second_confiance": None, "modele": "xgboost_v3"}
        if len(diag) > 1:
            diagnostic.update(type=diag[1], confiance=diag[2], second_type=diag[3], second_confiance=diag[4])
            historique.append({"horodatage": iso(cree + timedelta(seconds=64)), "source": "diagnostic",
                               "couleur": "rouge", "resume": f"{diag[1]}, confiance {round(diag[2] * 100)} %"})

        raisons_detection = []
        if a["couleur"] == "rouge":
            ev = premiere_anormale["evenement"]
            raisons_detection = [
                {"type": "jamais_vu" if ev == "E7" else "au_dessus_maximum", "evenement": ev,
                 "valeur": a["evenements"].count(ev), "habituel": 0 if ev == "E7" else 1},
                {"type": "ecart_mediane", "evenement": "E26", "valeur": a["evenements"].count("E26"), "habituel": 3},
                {"type": "ecart_mediane", "evenement": "E5", "valeur": a["evenements"].count("E5"), "habituel": 3},
            ]
        else:
            raisons_detection = [{"type": "deeplog", "evenement": lignes[-2]["evenement"], "valeur": 1, "habituel": 0}]

        explication = {"etat": "en_attente", "texte": "", "raisons_detection": raisons_detection,
                       "raisons_diagnostic": [], "hesitation": [], "fiche": None}
        if statut_diag in ("ok", "incertain"):
            pour, contre = RAISONS_DIAGNOSTIC[diag[1]]
            explication.update(
                etat="prete",
                raisons_diagnostic=[{"colonne": c, "valeur": v, "contribution": p, "phrase": t} for c, v, p, t in pour],
                hesitation=[{"colonne": c, "valeur": v, "contribution": p, "phrase": t} for c, v, p, t in contre],
                fiche=FICHES[diag[1]],
                texte=(f"Diagnostic : {diag[1]}, confiance {'élevée' if diag[2] >= 0.7 else 'faible'} "
                       f"({round(diag[2] * 100)} %). {FICHES[diag[1]]['sens']}"))
            if statut_diag == "incertain":
                explication["texte"] = (f"Diagnostic incertain : {diag[1]} ({round(diag[2] * 100)} %) et {diag[3]} "
                                        f"({round(diag[4] * 100)} %) sont trop proches. Vérifier à la main avant de conclure.")
        elif statut_diag == "trace_introuvable":
            explication.update(etat="prete", texte="Bloc anormal d'après les couches 1 et 2. Aucune trace n'a été reçue "
                                                   "après 10 essais : pas de diagnostic du type de panne.")
        elif statut_diag == "sans_trace":
            explication.update(etat="prete", texte="Bloc anormal d'après les couches 1 et 2. Ses lignes ne portent aucun "
                                                   "trace_id : le diagnostic du type de panne est impossible.")
        elif a["couleur"] == "orange":
            explication.update(etat="prete", texte="Suspect : DeepLog n'attendait pas cet événement. À confirmer par les "
                                                   "règles ou le One-Class SVM avant tout diagnostic.")
        else:
            explication["texte"] = "Bloc anormal d'après les couches 1 et 2. Diagnostic en cours."

        mis_a_jour = max(h["horodatage"] for h in historique)
        docs["alertes"].append((bloc, {
            "alerte_id": bloc, "block_id": bloc, "cree_le": detections[0][0], "mis_a_jour_le": mis_a_jour,
            "couleur": a["couleur"], "statut": a["statut"], "trace_id": trace_id, "nb_detections": len(detections),
            "derniere_detection": {"source": derniere[1]["source"], "score": derniere[1]["score"],
                                   "seuil": derniere[1]["seuil"], "session_numero": 1},
            "diagnostic": diagnostic, "explication": explication, "historique": historique}))

        if trace_id and statut_diag != "trace_introuvable":
            erreur = "connection refused" if diag[0] in ("ok", "incertain") else None
            spans = spans_de_trace(trace_id, lire(lignes[0]["horodatage"]), erreur)
            docs["spans"] += [(s["span_id"], s) for s in spans]
            docs["traces"].append((trace_id, {"trace_id": trace_id, "titre": "fs -copyToLocal",
                                              "debut": spans[0]["debut"], "fin": spans[0]["fin"], "nb_spans": len(spans),
                                              "statut": "complete", "caracteristiques": {"err_11": 1}}))

    # Le datanode-03 se tait depuis 2 minutes : ses lignes récentes sont reçues par le datanode-01
    for _, doc in docs["logs"]:
        if doc["noeud_id"] == "datanode-03" and maintenant - lire(doc["ingere_le"]) < timedelta(minutes=2):
            doc["noeud_id"], doc["fichier"] = "datanode-01", "datanode-01/hdfs-datanode.log"

    # Nœuds : compteurs cohérents avec les lignes écrites
    for noeud, ip in NOEUDS.items():
        siennes = [d for _, d in docs["logs"] if d["noeud_id"] == noeud]
        derniere = max((d["horodatage"] for d in siennes), default=iso(maintenant))
        silencieux = maintenant - lire(derniere) > timedelta(seconds=30)
        docs["noeuds"].append((noeud, {"noeud_id": noeud, "role": "namenode" if noeud == "namenode" else "datanode",
                                       "ip": ip, "dossier": noeud, "etat": "silencieux" if silencieux else "actif",
                                       "derniere_ligne_le": derniere, "nb_lignes": len(siennes)}))
    return docs


def lire(texte):
    return datetime.fromisoformat(texte.replace("Z", "+00:00"))


def ecrire(client, docs):
    actions = []
    for nom, liste in docs.items():
        for doc_id, doc in liste:
            meta = {"_index": index(nom)}
            if doc_id:
                meta["_id"] = doc_id
            actions += [{"index": meta}, doc]
    reponse = client.bulk(body=actions, refresh=True)
    erreurs = [i for i in reponse["items"] if next(iter(i.values())).get("status", 200) >= 300]
    return len(actions) // 2, erreurs


def effacer(client, docs):
    blocs = [a["bloc"] for a in ALERTES]
    normaux = sorted({d["block_ids"][0] for _, d in docs["logs"]} - set(blocs))
    client.delete_by_query(index=index("logs"), body={"query": {"terms": {"block_ids": blocs + normaux}}}, refresh=True)
    for nom in ("alertes", "detections", "sessions", "traces", "spans"):
        ids = [doc_id for doc_id, _ in docs[nom]]
        client.delete_by_query(index=index(nom), body={"query": {"ids": {"values": ids}}}, refresh=True)
    client.delete_by_query(index=index("sessions"), body={"query": {"prefix": {"session_id": "blk_"}}}, refresh=True)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--effacer", action="store_true", help="retirer les données de démonstration")
    args = p.parse_args()
    from opensearchpy import OpenSearch
    from systeme.commun.config import CONFIG
    client = OpenSearch(CONFIG["OPENSEARCH_URL"])
    docs = generer()
    if args.effacer:
        effacer(client, docs)
        print("Données de démonstration retirées (les nœuds restent : ils sont mis à jour par l'adaptateur)")
        return
    n, erreurs = ecrire(client, docs)
    print(f"{n} documents écrits, {len(erreurs)} refusés")
    for e in erreurs[:5]:
        print("  ", e)


if __name__ == "__main__":
    main()
