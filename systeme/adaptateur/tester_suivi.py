"""Teste le suivi des fichiers de logs (INF-04) dans un dossier temporaire, sans le simulateur.

Utilisation, depuis la racine du dépôt :  python systeme/adaptateur/tester_suivi.py
"""
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from systeme.adaptateur.adaptateur import suivre

LIGNE = "081109 203518 143 INFO dfs.DataNode$DataXceiver: Receiving block blk_{n} src: /10.0.0.1:1 dest: /10.0.0.1:2"


def ajouter(fichier, texte):
    with open(fichier, "a", encoding="utf-8", newline="") as f:
        f.write(texte)


def lancer(dossier, recues):
    arret = threading.Event()
    fil = threading.Thread(target=suivre, args=(dossier, lambda l, n, f: recues.append((l, n, f, time.time()))),
                           kwargs={"arret": arret}, daemon=True)
    fil.start()
    return arret, fil


def attendre(condition, delai=2.0):
    """Vérifie la condition toutes les 50 ms jusqu'à ce qu'elle soit vraie, ou jusqu'au délai."""
    fin = time.time() + delai
    while time.time() < fin:
        if condition():
            return True
        time.sleep(0.05)
    return condition()


def verifier(nom, condition):
    print(f"{'OK ' if condition else 'ECHEC'} {nom}")
    return condition


def main():
    ok = True
    with tempfile.TemporaryDirectory() as tmp:
        dossier = Path(tmp) / "logs"
        (dossier / "namenode").mkdir(parents=True)
        nn = dossier / "namenode" / "hdfs-namenode.log"
        nn.write_text("", encoding="utf-8")

        recues = []
        arret, fil = lancer(dossier, recues)
        time.sleep(0.5)

        # 1. Une ligne écrite arrive, en moins d'une seconde
        debut = time.time()
        ajouter(nn, LIGNE.format(n=1) + "\n")
        ok &= verifier("une ligne arrive", attendre(lambda: len(recues) == 1) and recues[0][1] == "namenode")
        if recues:
            ok &= verifier(f"en moins d'une seconde ({recues[0][3] - debut:.2f} s)", recues[0][3] - debut < 1)

        # 2. Une ligne écrite en deux fois n'est envoyée qu'une fois terminée
        ajouter(nn, LIGNE.format(n=2)[:40])
        time.sleep(0.6)   # ici on attend exprès : rien ne doit arriver
        ok &= verifier("une ligne pas finie attend", len(recues) == 1)
        ajouter(nn, LIGNE.format(n=2)[40:] + "\r\n")
        ok &= verifier("puis arrive entière, sans \\r",
                       attendre(lambda: len(recues) == 2) and recues[1][0] == LIGNE.format(n=2))

        # 3. Un nouveau nœud est vu tout seul
        (dossier / "datanode-04").mkdir()
        ajouter(dossier / "datanode-04" / "hdfs-datanode.log", LIGNE.format(n=3) + "\n" + LIGNE.format(n=4) + "\n")
        ok &= verifier("nouveau nœud suivi", attendre(lambda: len(recues) == 4)
                       and recues[3][1] == "datanode-04" and recues[3][2] == "datanode-04/hdfs-datanode.log")

        # 4. Après un redémarrage, rien n'est relu
        arret.set()
        fil.join()
        avant = len(recues)
        arret, fil = lancer(dossier, recues)
        time.sleep(1.0)   # ici aussi : rien ne doit arriver
        ok &= verifier("redémarrage sans relire", len(recues) == avant)
        ajouter(nn, LIGNE.format(n=5) + "\n")
        ok &= verifier("puis la suite arrive", attendre(lambda: len(recues) == avant + 1))

        # 5. Fichier vidé (simulateur remis à zéro) : on repart du début
        nn.write_text(LIGNE.format(n=6) + "\n", encoding="utf-8")
        ok &= verifier("fichier vidé puis réécrit", attendre(lambda: recues[-1][0] == LIGNE.format(n=6)))

        # 6. Beaucoup de lignes d'un coup : aucune perdue
        avant = len(recues)
        ajouter(nn, "".join(LIGNE.format(n=i) + "\n" for i in range(10_000)))
        ok &= verifier("10 000 lignes d'un coup", attendre(lambda: len(recues) - avant == 10_000, delai=5))

        # 7. Tout le dossier supprimé pendant le suivi (remise à zéro complète), puis recréé
        shutil.rmtree(dossier)
        time.sleep(1.5)   # plus d'une sauvegarde des positions : elle ne doit pas planter
        ok &= verifier("dossier supprimé : le suivi continue", fil.is_alive())
        (dossier / "namenode").mkdir(parents=True)
        avant = len(recues)
        ajouter(nn, LIGNE.format(n=7) + "\n")
        ok &= verifier("dossier recréé : la ligne arrive", attendre(lambda: len(recues) == avant + 1)
                       and recues[-1][0] == LIGNE.format(n=7))

        arret.set()
        fil.join()
    print("Suivi validé" if ok else "À corriger")


if __name__ == "__main__":
    main()