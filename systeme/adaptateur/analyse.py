"""Analyse d'une ligne brute (INF-05).

Reconnaît l'événement (E1 à E29) avec hdfs_v1/data/templates.csv, extrait les block_ids (blk_-?chiffres),
le trace_id (trace_id=... en fin de ligne), le niveau et le composant. Renvoie une Ligne (systeme/commun/formats.py).
"""
import csv
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from systeme.commun.config import chemin
from systeme.commun.formats import Ligne

# 081109 203518 143 INFO dfs.DataNode$DataXceiver: Receiving block blk_... trace_id=7B14C895409D3157
ENTETE = re.compile(r"^(\d{6}) (\d{6}) \d+ (\w+) ([^:]+): (.*)$")
TRACE = re.compile(r"\s+trace_id=(\S+)$")
BLOC = re.compile(r"blk_-?\d+")


def charger_modeles(fichier=None):
    """Transforme chaque modèle de templates.csv en expression régulière.

    [*] veut dire « n'importe quel texte » : on coupe le modèle sur [*], on protège chaque morceau
    avec re.escape (les points, les étoiles de BLOCK*...), puis on recolle avec .*
    On garde aussi la longueur du texte fixe : si deux modèles collent, on prend le plus précis.
    """
    fichier = fichier or chemin("DONNEES_V1") / "templates.csv"
    modeles = []
    with open(fichier, encoding="utf-8") as f:
        for rang in csv.DictReader(f):
            morceaux = rang["texte"].split("[*]")
            motif = re.compile(".*".join(re.escape(m) for m in morceaux), re.DOTALL)
            modeles.append((f"E{rang['num']}", motif, sum(len(m) for m in morceaux)))
    return modeles


MODELES = charger_modeles()


def trouver_evenement(message):
    """Numéro de l'événement (E1 à E29), ou None si aucun modèle ne correspond."""
    trouves = [(evenement, n) for evenement, motif, n in MODELES if motif.fullmatch(message)]
    if not trouves:
        return None
    return max(trouves, key=lambda t: t[1])[0]


def analyser(ligne_brute, noeud_id, fichier):
    """Ligne brute du fichier d'un nœud vers une Ligne normalisée, ou None si la ligne est illisible."""
    ligne_brute = ligne_brute.rstrip("\r\n")

    # 1. Le trace_id est à la fin : on le lit puis on le retire, pour qu'il ne gêne pas le reste
    trace_id = None
    m = TRACE.search(ligne_brute)
    if m:
        trace_id = None if m.group(1) == "-" else m.group(1)
        ligne_brute = ligne_brute[:m.start()]

    # 2. L'entête : date, heure, numéro de processus (ignoré), niveau, composant, puis le message
    m = ENTETE.match(ligne_brute)
    if not m:
        return None
    date, heure, niveau, composant, message = m.groups()
    horodatage = datetime.strptime(date + heure, "%y%m%d%H%M%S").strftime("%Y-%m-%dT%H:%M:%SZ")

    return Ligne(
        horodatage=horodatage,
        noeud_id=noeud_id,
        role="namenode" if noeud_id.startswith("namenode") else "datanode",
        fichier=fichier,
        niveau=niveau,
        composant=composant,
        message=message,
        evenement=trouver_evenement(message),
        block_ids=list(dict.fromkeys(BLOC.findall(message))),   # sans doublon, dans l'ordre
        trace_id=trace_id,
    )