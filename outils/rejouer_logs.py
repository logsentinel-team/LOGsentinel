"""Rejoueur de logs pour tester l'intégration (INF-08). Ce n'est PAS le simulateur (tâche SIM).

Il rejoue de vraies lignes de HDFS.log dans systeme/donnees_simulees/logs/<nœud>/, au rythme d'origine accéléré,
avec l'heure actuelle à la place de l'heure d'origine et « trace_id=- » en fin de ligne. Il sert à :
  - vérifier que l'adaptateur et OpenSearch tiennent le débit réel (x10, x100) ;
  - donner aux modules du cœur (DT1, DT2) un vrai flux de lignes avant que le simulateur soit prêt.
Pas de traces, pas d'injection d'anomalies, pas d'API de contrôle : tout cela reste le travail de SIM.

Utilisation, depuis la racine du dépôt (OpenSearch et le cœur lancés) :
    python outils/rejouer_logs.py --lignes 20000 --vitesse 10
"""
import argparse
import io
import re
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path
from zlib import crc32

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from systeme.commun.config import chemin, index

ENTETE = re.compile(r"^(\d{6}) (\d{6}) (\d+ \w+ ([^:]+): (.*))$")
IP = re.compile(r"(\d+\.\d+\.\d+\.\d+)")
COMPOSANTS_NAMENODE = ("dfs.FSNamesystem", "dfs.PendingReplicationMonitor")


def noeud_de(composant, message, nb_datanodes):
    """Namenode d'après le composant ; sinon un DataNode choisi par l'IP citée (la même IP va au même nœud)."""
    if composant.startswith(COMPOSANTS_NAMENODE):
        return "namenode", "hdfs-namenode.log"
    ip = IP.search(message)
    numero = crc32((ip.group(1) if ip else message).encode()) % nb_datanodes + 1
    return f"datanode-{numero:02d}", "hdfs-datanode.log"


def lignes_de_hdfs(debut, nombre):
    archive = zipfile.ZipFile(chemin("ZIP_HDFS_V1"))
    with io.TextIOWrapper(archive.open("HDFS.log"), encoding="utf-8") as f:
        for i, brute in enumerate(f):
            if i < debut:
                continue
            if i >= debut + nombre:
                break
            m = ENTETE.match(brute.rstrip("\n"))
            if m:
                yield int(m.group(2)), m.group(3), m.group(4), m.group(5)


def secondes(hhmmss):
    return hhmmss // 10000 * 3600 + hhmmss // 100 % 100 * 60 + hhmmss % 100


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--debut", type=int, default=0, help="numéro de la première ligne de HDFS.log")
    p.add_argument("--lignes", type=int, default=20000, help="nombre de lignes à rejouer")
    p.add_argument("--vitesse", type=float, default=10, help="accélération du temps d'origine (x10, x100...)")
    p.add_argument("--datanodes", type=int, default=3)
    p.add_argument("--sans-verification", action="store_true", help="ne pas compter les lignes dans OpenSearch")
    args = p.parse_args()

    dossier = chemin("DOSSIER_LOGS")
    client, avant = None, 0
    if not args.sans_verification:
        from opensearchpy import OpenSearch
        from systeme.commun.config import CONFIG
        client = OpenSearch(CONFIG["OPENSEARCH_URL"])
        avant = client.count(index=index("logs"))["count"]

    fichiers, ecrites, precedent = {}, 0, None
    debut_reel = time.time()
    dernier_bilan = debut_reel
    try:
        for hhmmss, reste, composant, message in lignes_de_hdfs(args.debut, args.lignes):
            # Respecter les écarts de temps d'origine, divisés par la vitesse
            t = secondes(hhmmss)
            if precedent is not None and t > precedent:
                time.sleep((t - precedent) / args.vitesse)
            precedent = t if precedent is None or t > precedent else precedent

            noeud, nom = noeud_de(composant, message, args.datanodes)
            if noeud not in fichiers:
                (dossier / noeud).mkdir(parents=True, exist_ok=True)
                fichiers[noeud] = open(dossier / noeud / nom, "a", encoding="utf-8", newline="\n")
            fichiers[noeud].write(f"{datetime.now():%y%m%d %H%M%S} {reste} trace_id=-\n")
            ecrites += 1

            if time.time() - dernier_bilan >= 2:
                for f in fichiers.values():
                    f.flush()
                duree = time.time() - debut_reel
                print(f"{ecrites} lignes écrites, {ecrites / duree:.0f} lignes/s")
                dernier_bilan = time.time()
            elif ecrites % 200 == 0:
                for f in fichiers.values():
                    f.flush()
    finally:
        for f in fichiers.values():
            f.close()

    duree = time.time() - debut_reel
    print(f"Terminé : {ecrites} lignes en {duree:.1f} s ({ecrites / max(duree, 0.001):.0f} lignes/s), "
          f"nœuds : {', '.join(sorted(fichiers))}")

    if client:
        # Toutes les lignes écrites doivent arriver dans logs ; on mesure le retard à la fin
        fin_ecriture = time.time()
        while time.time() - fin_ecriture < 60:
            client.indices.refresh(index=index("logs"))
            arrivees = client.count(index=index("logs"))["count"] - avant
            if arrivees >= ecrites:
                break
            time.sleep(0.5)
        retard = time.time() - fin_ecriture
        print(f"Dans OpenSearch : {arrivees} / {ecrites} lignes, dernière arrivée {retard:.1f} s après la fin")
        print("Débit tenu" if arrivees == ecrites and retard < 2 else "Retard ou lignes manquantes : à regarder")


if __name__ == "__main__":
    main()