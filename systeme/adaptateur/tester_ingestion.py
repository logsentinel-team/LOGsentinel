"""Teste l'ingestion (INF-06) de bout en bout avec le vrai OpenSearch :
une ligne écrite dans un fichier arrive dans logsentinel-logs, compte dans logsentinel-noeuds et passe au cœur.

Il faut OpenSearch lancé et les index créés. Utilisation, depuis la racine du dépôt :
    python systeme/adaptateur/tester_ingestion.py
"""
import queue
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from opensearchpy import OpenSearch, NotFoundError
from systeme.adaptateur.ingestion import lancer
from systeme.commun.config import CONFIG, index

NOEUD = "datanode-test"
LIGNE = "{date} 143 INFO dfs.DataNode$DataXceiver: Receiving block {bloc} src: /10.0.0.1:1 dest: /10.0.0.1:2\n"
BLOC_UNIQUE = "blk_-7770000000000000001"   # vérifications 1 à 4
BLOC_APRES = "blk_-8880000000000000001"    # vérification 6 : un autre préfixe que la rafale (blk_-777...)


def ligne(bloc):
    return LIGNE.format(date=datetime.now().strftime("%y%m%d %H%M%S"), bloc=bloc)


def ajouter(fichier, texte):
    with open(fichier, "a", encoding="utf-8", newline="") as f:
        f.write(texte)


def attendre(condition, delai=3.0):
    fin = time.time() + delai
    while time.time() < fin:
        if condition():
            return True
        time.sleep(0.05)
    return condition()


def verifier(nom, condition):
    print(f"{'OK ' if condition else 'ECHEC'} {nom}")
    return condition


def nettoyer(client):
    """Efface tout ce que le test a écrit, pour laisser les index propres."""
    client.delete_by_query(index=index("logs"), body={"query": {"term": {"noeud_id": NOEUD}}}, refresh=True)
    try:
        client.delete(index=index("noeuds"), id=NOEUD, refresh=True)
    except NotFoundError:
        pass


def main():
    client = OpenSearch(CONFIG["OPENSEARCH_URL"])
    nettoyer(client)
    ok = True

    def compter(requete):
        return client.count(index=index("logs"), body={"query": requete})["count"]

    with tempfile.TemporaryDirectory() as tmp:
        dossier = Path(tmp) / "logs"
        (dossier / NOEUD).mkdir(parents=True)
        fichier = dossier / NOEUD / "hdfs-datanode.log"
        fichier.write_text("", encoding="utf-8")

        file_coeur, arret = queue.Queue(), threading.Event()
        ingestion, fil = lancer(file_coeur, arret, dossier_logs=dossier, fichier_positions=None, client=client)
        time.sleep(0.5)

        # 1. Le critère de la tâche : une ligne écrite est cherchable dans logs en moins d'une seconde
        debut = time.time()
        ajouter(fichier, ligne(BLOC_UNIQUE))
        trouvee = attendre(lambda: compter({"term": {"block_ids": BLOC_UNIQUE}}) == 1)
        latence = time.time() - debut
        ok &= verifier("la ligne est dans logsentinel-logs", trouvee)
        ok &= verifier(f"en moins d'une seconde ({latence:.2f} s)", trouvee and latence < 1)

        # 2. Avec son événement et ses champs
        if trouvee:
            doc = client.search(index=index("logs"), body={"query": {"term": {"block_ids": BLOC_UNIQUE}}})
            doc = doc["hits"]["hits"][0]["_source"]
            ok &= verifier("événement E5, nœud, block_id, ingere_le",
                           doc["evenement"] == "E5" and doc["noeud_id"] == NOEUD
                           and doc["block_ids"] == [BLOC_UNIQUE] and doc["ingere_le"] and doc["trace_id"] is None)

        # 3. Elle est passée au cœur, après l'indexation
        try:
            recue = file_coeur.get(timeout=2)
            ok &= verifier("passée au cœur par la file", recue.block_ids == [BLOC_UNIQUE] and recue.evenement == "E5")
        except queue.Empty:
            ok &= verifier("passée au cœur par la file", False)

        # 4. Le nœud est compté dans logsentinel-noeuds
        noeud = client.get(index=index("noeuds"), id=NOEUD)["_source"]
        ok &= verifier("nœud actif avec 1 ligne", noeud["etat"] == "actif" and noeud["nb_lignes"] == 1
                       and noeud["role"] == "datanode")

        # 5. Une rafale de 5 000 lignes : toutes indexées, toutes passées au cœur, compteur juste
        debut = time.time()
        ajouter(fichier, "".join(ligne(f"blk_-777{i:016d}") for i in range(2, 5002)))
        toutes = attendre(lambda: compter({"term": {"noeud_id": NOEUD}}) == 5001, delai=15)
        ok &= verifier(f"5 000 lignes indexées ({time.time() - debut:.1f} s)", toutes)
        ok &= verifier("5 000 lignes passées au cœur", attendre(lambda: file_coeur.qsize() == 5000, delai=5))
        noeud = client.get(index=index("noeuds"), id=NOEUD)["_source"]
        ok &= verifier("compteur du nœud à 5 001", noeud["nb_lignes"] == 5001)

        # 6. Une ligne illisible est ignorée, et la ligne suivante passe quand même
        ajouter(fichier, "ceci n'est pas une ligne HDFS\n" + ligne(BLOC_APRES))
        ok &= verifier("ligne illisible comptée et ignorée", attendre(lambda: ingestion.illisibles == 1))
        ok &= verifier("la ligne suivante passe",
                       attendre(lambda: compter({"term": {"block_ids": BLOC_APRES}}) == 1))

        arret.set()
        fil.join()

    nettoyer(client)
    print("Ingestion validée" if ok else "À corriger")


if __name__ == "__main__":
    main()