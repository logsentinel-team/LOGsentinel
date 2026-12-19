"""Adaptateur (INF-04, INF-06) : suit tous les fichiers de systeme/donnees_simulees/logs/, comme Filebeat.

Un dossier par nœud (namenode/, datanode-01/...), un fichier .log par dossier. Toutes les 0,2 s, l'adaptateur
regarde chaque fichier et lit ce qui a été ajouté depuis la dernière fois. Il retient où il s'est arrêté
dans chaque fichier (positions.json) pour ne jamais relire une ligne après un redémarrage.
"""
import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from systeme.commun.config import chemin


class Suivi:
    """Position de lecture d'un fichier et morceau de ligne pas encore terminé."""

    def __init__(self, position=0):
        self.position = position
        self.reste = b""


def charger_positions(fichier_positions):
    if fichier_positions and fichier_positions.exists():
        return json.loads(fichier_positions.read_text(encoding="utf-8"))
    return {}


def enregistrer_positions(fichier_positions, suivis):
    if not fichier_positions:
        return
    # On n'enregistre que les lignes terminées : le morceau en attente sera relu au redémarrage
    positions = {nom: s.position - len(s.reste) for nom, s in suivis.items()}
    try:
        fichier_positions.parent.mkdir(parents=True, exist_ok=True)
        temporaire = fichier_positions.with_suffix(".tmp")
        temporaire.write_text(json.dumps(positions, indent=1), encoding="utf-8")
        temporaire.replace(fichier_positions)
    except OSError as erreur:
        # Ne jamais arrêter le suivi pour ça : on réessaiera à la prochaine sauvegarde
        print(f"Positions non enregistrées : {erreur}")


def lire_nouveau(dossier_logs, chemin_fichier, suivi, envoyer_au_coeur):
    """Lit ce qui a été ajouté au fichier et envoie chaque ligne complète. Renvoie le nombre de lignes."""
    taille = chemin_fichier.stat().st_size
    if taille < suivi.position:
        # Le fichier a raccourci : le simulateur a été remis à zéro, on repart du début
        suivi.position, suivi.reste = 0, b""
    if taille == suivi.position:
        return 0

    with open(chemin_fichier, "rb") as f:
        f.seek(suivi.position)
        nouveau = f.read()
    suivi.position += len(nouveau)

    morceaux = (suivi.reste + nouveau).split(b"\n")
    suivi.reste = morceaux.pop()          # le dernier morceau n'a pas encore son retour à la ligne
    noeud_id = chemin_fichier.parent.name
    fichier = chemin_fichier.relative_to(dossier_logs).as_posix()
    n = 0
    for brute in morceaux:
        texte = brute.decode("utf-8", errors="replace").rstrip("\r")
        if texte:
            envoyer_au_coeur(texte, noeud_id, fichier)
            n += 1
    return n


def suivre(dossier_logs, envoyer_au_coeur, arret=None, pause=0.2, fichier_positions="defaut", apres_passage=None):
    """Suit tous les dossiers de nœuds et appelle envoyer_au_coeur(ligne_brute, noeud_id, fichier) pour chaque ligne.

    arret : threading.Event pour arrêter proprement (sinon tourne jusqu'à Ctrl+C).
    fichier_positions : où retenir les positions ; None pour toujours repartir du début (tests).
    apres_passage : fonction appelée après chaque tour, avant d'enregistrer les positions (INF-06 y indexe
    les lignes du tour : si OpenSearch est absent, elle attend, et les positions n'avancent pas).
    """
    dossier_logs = Path(dossier_logs)
    dossier_logs.mkdir(parents=True, exist_ok=True)
    if fichier_positions == "defaut":
        fichier_positions = dossier_logs.parent / "positions_adaptateur.json"
    arret = arret or threading.Event()

    suivis = {nom: Suivi(pos) for nom, pos in charger_positions(fichier_positions).items()}
    derniere_sauvegarde = time.time()

    while not arret.is_set():
        vus = set()
        for chemin_fichier in sorted(dossier_logs.glob("*/*.log")):
            nom = chemin_fichier.relative_to(dossier_logs).as_posix()
            vus.add(nom)
            if nom not in suivis:
                print(f"Nouveau fichier suivi : {nom}")
                suivis[nom] = Suivi()
            try:
                lire_nouveau(dossier_logs, chemin_fichier, suivis[nom], envoyer_au_coeur)
            except OSError as erreur:
                print(f"Lecture impossible de {nom} : {erreur}")
        for nom in set(suivis) - vus:
            # Fichier supprimé (nœud retiré ou simulateur remis à zéro) : s'il revient, on le relira du début
            print(f"Fichier disparu : {nom}")
            del suivis[nom]
        if apres_passage:
            apres_passage()
        if time.time() - derniere_sauvegarde >= 1:
            enregistrer_positions(fichier_positions, suivis)
            derniere_sauvegarde = time.time()
        arret.wait(pause)

    enregistrer_positions(fichier_positions, suivis)


if __name__ == "__main__":
    # Essai à la main : affiche chaque nouvelle ligne
    def afficher(ligne_brute, noeud_id, fichier):
        print(f"[{noeud_id}] {ligne_brute}")

    dossier = chemin("DOSSIER_LOGS")
    print(f"Suivi de {dossier} (Ctrl+C pour arrêter)")
    try:
        suivre(dossier, afficher)
    except KeyboardInterrupt:
        print("Arrêt")