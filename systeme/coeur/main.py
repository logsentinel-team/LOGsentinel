"""Lance le cœur : reçoit les lignes de l'adaptateur et relie les modules par des files (INF-06, INF-08)."""
import queue
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from systeme.adaptateur.ingestion import lancer as lancer_adaptateur


def main():
    file_lignes = queue.Queue()        # lignes normalisées, déjà indexées dans logsentinel-logs
    arret = threading.Event()
    ingestion, fil = lancer_adaptateur(file_lignes, arret)
    print("Cœur lancé : l'adaptateur tourne")
    try:
        while True:
            ligne = file_lignes.get()
            # DT1-01 branchera ici : etats = regroupeur.ajouter_ligne(ligne), puis la couche 1
            # DT2-01 ajoutera la vérification des blocs silencieux (blocs_silencieux, toutes les secondes)
    except KeyboardInterrupt:
        arret.set()
        fil.join()
        print("Arrêt du cœur")


if __name__ == "__main__":
    main()