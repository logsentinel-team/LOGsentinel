"""Ingestion (INF-06) : chaque ligne lue par l'adaptateur est analysée, indexée dans logsentinel-logs,
compte pour son nœud dans logsentinel-noeuds, puis passe au cœur par une file interne.

Ordre voulu par le contrat : d'abord OpenSearch, ensuite la file du cœur. Les lignes d'un tour de l'adaptateur
(0,2 s) partent ensemble dans une seule requête bulk : c'est ce qui permet de suivre des milliers de lignes par seconde.
"""
import queue
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from opensearchpy import OpenSearch
from systeme.adaptateur.adaptateur import suivre
from systeme.adaptateur.analyse import analyser
from systeme.commun.config import CONFIG, chemin, index

SILENCE_S = 30          # un nœud sans ligne depuis 30 s (heure réelle) passe à « silencieux »
TAILLE_MAX_LOT = 2000   # au-delà, on envoie sans attendre la fin du tour (rattrapage d'un gros retard)


def maintenant():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class Ingestion:
    def __init__(self, client, file_coeur=None, arret=None):
        self.client = client
        self.file_coeur = file_coeur
        self.arret = arret or threading.Event()
        self.lot = []                  # lignes analysées du tour en cours
        self.noeuds = {}               # noeud_id -> [dernière ligne (heure réelle), état]
        self.illisibles = 0
        self.total = 0

    # --- Appelé par suivre() pour chaque ligne brute ---
    def recevoir(self, ligne_brute, noeud_id, fichier):
        ligne = analyser(ligne_brute, noeud_id, fichier)
        if ligne is None:
            self.illisibles += 1
            print(f"Ligne illisible ignorée ({fichier}) : {ligne_brute[:80]}")
            return
        self.lot.append(ligne)
        if len(self.lot) >= TAILLE_MAX_LOT:
            self.envoyer()

    # --- Appelé par suivre() à la fin de chaque tour ---
    def envoyer(self):
        if self.lot:
            lot, self.lot = self.lot, []
            self._bulk(self._actions(lot))
            # Les lignes sont dans OpenSearch : maintenant seulement, on les passe au cœur
            if self.file_coeur is not None:
                for ligne in lot:
                    self.file_coeur.put(ligne)
            self.total += len(lot)
        self._noeuds_silencieux()

    def _actions(self, lot):
        ingere_le = maintenant()
        actions, par_noeud = [], {}
        for ligne in lot:
            doc = ligne.vers_dict()
            doc["ingere_le"] = ingere_le
            actions += [{"index": {"_index": index("logs")}}, doc]
            par_noeud.setdefault(ligne.noeud_id, []).append(ligne)

        # Un seul document par nœud : on ajoute le nombre de lignes du tour au compteur déjà stocké
        for noeud_id, lignes in par_noeud.items():
            derniere = lignes[-1]
            actions += [
                {"update": {"_index": index("noeuds"), "_id": noeud_id}},
                {
                    "script": {
                        "source": "ctx._source.nb_lignes += params.n; ctx._source.derniere_ligne_le = params.d;"
                                  " ctx._source.etat = 'actif'",
                        "params": {"n": len(lignes), "d": derniere.horodatage},
                    },
                    "upsert": {
                        "noeud_id": noeud_id, "role": derniere.role, "dossier": noeud_id, "ip": None,
                        "etat": "actif", "derniere_ligne_le": derniere.horodatage, "nb_lignes": len(lignes),
                    },
                },
            ]
            self.noeuds[noeud_id] = [time.time(), "actif"]
        return actions

    def _noeuds_silencieux(self):
        actions = []
        for noeud_id, etat in self.noeuds.items():
            if etat[1] == "actif" and time.time() - etat[0] > SILENCE_S:
                etat[1] = "silencieux"
                actions += [{"update": {"_index": index("noeuds"), "_id": noeud_id}},
                            {"doc": {"etat": "silencieux"}}]
                print(f"{noeud_id} : aucune ligne depuis {SILENCE_S} s, état silencieux")
        if actions:
            self._bulk(actions)

    def _bulk(self, actions):
        """Envoie à OpenSearch. S'il ne répond pas, on attend et on recommence : aucune ligne n'est perdue."""
        attente = 1
        while True:
            try:
                reponse = self.client.bulk(body=actions)
                break
            except Exception as erreur:
                if self.arret.is_set():
                    print(f"Arrêt demandé, {len(actions)} actions non envoyées")
                    return
                print(f"OpenSearch injoignable ({type(erreur).__name__}), nouvel essai dans {attente} s")
                self.arret.wait(attente)
                attente = min(attente * 2, 30)
        if reponse.get("errors"):
            # Erreur sur un document précis (champ mal formé...) : on le signale, sans bloquer les autres
            for item in reponse["items"]:
                resultat = next(iter(item.values()))
                if resultat.get("status", 200) >= 300:
                    print(f"Document refusé par OpenSearch : {resultat.get('error')}")


def lancer(file_coeur=None, arret=None, dossier_logs=None, fichier_positions="defaut", client=None):
    """Lance l'adaptateur dans un fil séparé. C'est ce qu'appelle le cœur (systeme/coeur/main.py)."""
    arret = arret or threading.Event()
    client = client or OpenSearch(CONFIG["OPENSEARCH_URL"])
    ingestion = Ingestion(client, file_coeur, arret)
    fil = threading.Thread(
        target=suivre,
        args=(dossier_logs or chemin("DOSSIER_LOGS"), ingestion.recevoir),
        kwargs={"arret": arret, "fichier_positions": fichier_positions, "apres_passage": ingestion.envoyer},
        name="adaptateur", daemon=True,
    )
    fil.start()
    return ingestion, fil


if __name__ == "__main__":
    # Essai sans le cœur : les lignes vont dans OpenSearch, et on affiche un bilan toutes les 5 s
    arret = threading.Event()
    ingestion, fil = lancer(file_coeur=queue.Queue(), arret=arret)
    print(f"Adaptateur lancé sur {chemin('DOSSIER_LOGS')} (Ctrl+C pour arrêter)")
    try:
        while True:
            time.sleep(5)
            print(f"{ingestion.total} lignes indexées, {ingestion.illisibles} illisibles")
    except KeyboardInterrupt:
        arret.set()
        fil.join()
        print("Arrêt")