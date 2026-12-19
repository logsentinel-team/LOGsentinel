"""Valide l'analyse des lignes (INF-05) sur le vrai HDFS.log.

Compare, bloc par bloc, les événements trouvés par analyser() avec les séquences de Loghub
(Event_traces.csv), celles qui ont servi à entraîner les modèles.
Utilisation, depuis la racine du dépôt :  python systeme/adaptateur/valider_analyse.py 200000
"""
import csv
import io
import sys
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from systeme.adaptateur.analyse import analyser
from systeme.commun.config import chemin

csv.field_size_limit(10**8)


def exemples_du_simulateur():
    """Les deux formes de fin de ligne écrites par le simulateur."""
    avec = analyser("261219 160105 143 INFO dfs.DataNode$DataXceiver: Receiving block blk_-1608999687919862906 "
                    "src: /10.250.19.102:54106 dest: /10.250.19.102:50010 trace_id=7B14C895409D3157",
                    "datanode-01", "datanode-01/hdfs-datanode.log")
    sans = analyser("261219 160106 35 INFO dfs.FSNamesystem: BLOCK* NameSystem.allocateBlock: "
                    "/user/root/part-00001. blk_-1608999687919862906 trace_id=-",
                    "namenode", "namenode/hdfs-namenode.log")
    assert avec.evenement == "E5" and avec.trace_id == "7B14C895409D3157", avec
    assert avec.horodatage == "2026-12-19T16:01:05Z" and avec.role == "datanode", avec
    assert avec.block_ids == ["blk_-1608999687919862906"] and "trace_id" not in avec.message, avec
    assert sans.evenement == "E22" and sans.trace_id is None and sans.role == "namenode", sans
    print("Lignes du simulateur : correctes")


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200_000
    exemples_du_simulateur()

    archive = zipfile.ZipFile(chemin("ZIP_HDFS_V1"))
    sequences, illisibles, sans_evenement = {}, 0, 0
    debut = time.time()
    with io.TextIOWrapper(archive.open("HDFS.log"), encoding="utf-8") as f:
        for i, brute in enumerate(f):
            if i >= n:
                break
            ligne = analyser(brute, "datanode-01", "HDFS.log")
            if ligne is None:
                illisibles += 1
                continue
            if ligne.evenement is None:
                sans_evenement += 1
                continue
            for bloc in ligne.block_ids:
                sequences.setdefault(bloc, []).append(ligne.evenement)
    duree = time.time() - debut
    print(f"{n} lignes en {duree:.1f} s, soit {n / duree:.0f} lignes par seconde")
    print(f"illisibles : {illisibles}, sans événement : {sans_evenement}, blocs vus : {len(sequences)}")

    # Les lignes lues sont le début du fichier : notre séquence doit être le début de celle de Loghub
    identiques, differents = 0, 0
    with io.TextIOWrapper(archive.open("preprocessed/Event_traces.csv"), encoding="utf-8") as f:
        for rang in csv.DictReader(f):
            nous = sequences.get(rang["BlockId"])
            if nous is None:
                continue
            loghub = rang["Features"].strip("[]").split(",")
            if loghub[:len(nous)] == nous:
                identiques += 1
            else:
                differents += 1
                if differents <= 3:
                    print("différent :", rang["BlockId"], nous[:10], loghub[:10])
    print(f"blocs identiques à Loghub : {identiques}, différents : {differents}")
    print("Analyse validée" if differents == 0 and illisibles == 0 and sans_evenement == 0 else "À corriger")


if __name__ == "__main__":
    main()