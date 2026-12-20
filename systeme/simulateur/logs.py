
"""Sous-simulateur de logs (SIM-02, SIM-03 et intégration SIM-04).

Rejoue les lignes TEST de HDFS.log :
- remplace l'horodatage par l'heure simulée ;
- ajoute le trace_id de la session ;
- distribue les lignes entre les nœuds HDFS.
"""

import random
import re
import time
from datetime import datetime
from pathlib import Path

import pandas as pd


# Lecture et filtrage des logs

def charger_blocs_test(chemin_counts):
    """Charge les identifiants des blocs appartenant au jeu TEST."""
    df = pd.read_parquet(chemin_counts)

    blocs_test = df.loc[
        df["split"] == "test",
        "block_id"
    ]

    return set(blocs_test.dropna().astype(str))


def charger_blocs_anormaux(chemin_counts):
    """Charge les blocs anormaux du jeu TEST (label = 1)."""
    df = pd.read_parquet(chemin_counts)

    blocs = df.loc[
        (df["split"] == "test") & (df["label"] == 1),
        "block_id"
    ]

    return set(blocs.dropna().astype(str))


def extraire_blocs(ligne):
    """Extrait les identifiants de blocs présents dans une ligne."""
    return set(re.findall(r"blk_-?\d+", ligne))


def premier_bloc_test(ligne, blocs_test):
    """Retourne le premier bloc TEST rencontré dans la ligne."""
    for correspondance in re.finditer(r"blk_-?\d+", ligne):
        block_id = correspondance.group(0)

        if block_id in blocs_test:
            return block_id

    return None


def lire_logs_test(chemin_logs, blocs_test):
    """Génère les lignes contenant au moins un bloc TEST."""
    with Path(chemin_logs).open("r", encoding="utf-8") as fichier:
        for ligne in fichier:
            if extraire_blocs(ligne).intersection(blocs_test):
                yield ligne.rstrip("\n")


# Écriture des logs

def ecrire_ligne(ligne, dossier_logs, nom_fichier):
    """Ajoute une ligne dans le fichier de log indiqué."""
    dossier = Path(dossier_logs)
    dossier.mkdir(parents=True, exist_ok=True)

    chemin_fichier = dossier / nom_fichier

    with chemin_fichier.open("a", encoding="utf-8") as fichier:
        fichier.write(ligne.rstrip("\n") + "\n")


# Gestion des horodatages

def extraire_horodatage(ligne):
    """Extrait la date et l'heure originales d'une ligne HDFS."""
    correspondance = re.match(r"^(\d{6}) (\d{6}) ", ligne)

    if not correspondance:
        raise ValueError(f"Horodatage invalide : {ligne}")

    date = correspondance.group(1)
    heure = correspondance.group(2)

    return datetime.strptime(
        f"{date} {heure}",
        "%y%m%d %H%M%S"
    )


def calculer_decalage(horodatage, origine):
    """Calcule le temps écoulé depuis le premier événement."""
    return horodatage - origine


def remplacer_horodatage(ligne, heure_simulee, trace_id="-"):
    """Remplace l'horodatage et ajoute le trace_id."""
    nouvelle_heure = heure_simulee.strftime("%y%m%d %H%M%S")

    ligne_modifiee = re.sub(
        r"^\d{6} \d{6}",
        nouvelle_heure,
        ligne,
        count=1
    )

    # Évite de conserver un ancien trace_id.
    ligne_modifiee = re.sub(
        r"\s+trace_id=\S+$",
        "",
        ligne_modifiee
    )

    return ligne_modifiee.rstrip() + f" trace_id={trace_id}"


# SIM-02 / SIM-03 / intégration SIM-04

def rejouer_logs(chemin_logs, blocs_test, simulateur, dossier_sortie,
                 max_lignes=None, generation=None, blocs_anormaux=None):
    """Rejoue les lignes TEST et les distribue entre les nœuds HDFS."""
    if simulateur.etat == "arrete":
        return 0

    if blocs_anormaux is None:
        blocs_anormaux = set()

    origine_logs = None
    debut_simulation = simulateur.heure_simulee()
    nombre_lignes = 0

    # Correspondance IP -> DataNode stable pendant le replay.
    correspondance_ip = simulateur.correspondance_ip

    for ligne in lire_logs_test(chemin_logs, blocs_test):
        if max_lignes is not None and nombre_lignes >= max_lignes:
            break

        horodatage = extraire_horodatage(ligne)

        if origine_logs is None:
            origine_logs = horodatage

        decalage = calculer_decalage(horodatage, origine_logs)
        heure_cible = debut_simulation + decalage

        while True:
            with simulateur.verrou:
                if simulateur.etat == "arrete" or (
                    generation is not None and simulateur.generation != generation
                ):
                    return nombre_lignes

                if (
                    simulateur.etat == "en_cours"
                    and simulateur.heure_simulee() >= heure_cible
                ):
                    ids_ligne = extraire_blocs(ligne)
                    # Les blocs injectés ne doivent pas être rejoués naturellement.
                    if ids_ligne.intersection(simulateur.blocs_injectes):
                        break

                    block_id = premier_bloc_test(ligne, blocs_test)
                    if block_id is None:
                        break

                    # Ne créer une session qu'après vérification du nœud.
                    try:
                        noeud = noeud_de_la_ligne(
                            ligne, simulateur.nb_datanodes, correspondance_ip
                        )
                    except ValueError:
                        break

                    if noeud in simulateur.noeuds_arretes:
                        break

                    session_id, trace_id = simulateur.obtenir_session(
                        block_id, heure_cible
                    )
                    ligne_modifiee = remplacer_horodatage(
                        ligne, heure_cible, trace_id
                    )
                    nom_fichier = (
                        "hdfs-namenode.log" if noeud == "namenode"
                        else "hdfs-datanode.log"
                    )

                    ecrire_ligne(
                        ligne_modifiee,
                        Path(dossier_sortie) / noeud,
                        nom_fichier
                    )
                    simulateur.blocs_rejoues.update(ids_ligne)

                    if block_id in blocs_anormaux:
                        simulateur.planifier_trace_naturelle(
                            session_id, trace_id, heure_cible
                        )

                    nombre_lignes += 1
                    break

            time.sleep(0.01)

    return nombre_lignes


# SIM-03 : identification des DataNodes

def extraire_ip_datanode(ligne):
    """Extrait l'IP du DataNode destinataire."""
    correspondance = re.search(
        r"dest:\s*/(\d{1,3}(?:\.\d{1,3}){3}):",
        ligne
    )

    if correspondance:
        return correspondance.group(1)

    correspondance = re.search(
        r"/(\d{1,3}(?:\.\d{1,3}){3}):",
        ligne
    )

    if correspondance:
        return correspondance.group(1)

    return None


def noeud_de_la_ligne(ligne, nb_datanodes, correspondance_ip):
    """Détermine le nœud auquel appartient une ligne HDFS."""

    composants_namenode = [
        "dfs.FSNamesystem",
        "dfs.NameNode",
        "dfs.SecondaryNameNode",
        "dfs.PendingReplicationBlocks",
        "dfs.BlockManager",
        "dfs.DatanodeManager",
        "dfs.LeaseManager",
    ]

    if any(composant in ligne for composant in composants_namenode):
        return "namenode"

    composants_datanode = [
        "dfs.DataNode",
        "dfs.FSDataset",
        "dfs.DataBlockScanner",
        "dfs.DataXceiver",
        "dfs.FSDatasetAsyncDiskService",
    ]

    if any(composant in ligne for composant in composants_datanode):
        ip = extraire_ip_datanode(ligne)

        if ip is None:
            match = re.search(r"blk_-?\d+", ligne)

            if match is None:
                raise ValueError(
                    f"Impossible d'identifier le DataNode : {ligne}"
                )

            numero_bloc = abs(
                int(match.group(0).replace("blk_", ""))
            )
            numero_noeud = (numero_bloc % nb_datanodes) + 1

            return f"datanode-{numero_noeud:02d}"

        if ip not in correspondance_ip:
            numero = (len(correspondance_ip) % nb_datanodes) + 1
            correspondance_ip[ip] = f"datanode-{numero:02d}"

        return correspondance_ip[ip]

    raise ValueError(f"Type de nœud non reconnu : {ligne}")


# Injection des logs anormaux : SIM-06 / SIM-07

def injecter_logs_anormaux(
    chemin_logs,
    blocs_anormaux,
    simulateur,
    dossier_sortie,
    nombre=1,
    noeud_cible=None,
    heure_injection=None,
    generation=None,
):
    """Injecte des blocs TEST complets, jamais émis auparavant."""
    if type(nombre) is not int or nombre < 1:
        raise ValueError("Le nombre de blocs doit être un entier positif.")

    with simulateur.verrou:
        if generation is None:
            generation = simulateur.generation
        if (simulateur.etat != "en_cours"
                or simulateur.generation != generation):
            raise RuntimeError("Injection annulée : simulateur non disponible.")

    lignes_par_bloc = {}
    blocs_ambigus = set()
    for ligne in lire_logs_test(chemin_logs, blocs_anormaux):
        ids = extraire_blocs(ligne)
        if len(ids) != 1:
            blocs_ambigus.update(ids)
            continue
        block_id = next(iter(ids))
        lignes_par_bloc.setdefault(block_id, []).append(ligne)

    with simulateur.verrou:
        if (simulateur.etat != "en_cours"
                or simulateur.generation != generation):
            raise RuntimeError("Injection annulée : pause ou réinitialisation.")

        candidats = [
            b for b in lignes_par_bloc
            if b not in blocs_ambigus
            and b not in simulateur.blocs_rejoues
            and b not in simulateur.blocs_injectes
        ]
        random.shuffle(candidats)

        selection = []
        for block_id in candidats:
            try:
                lignes_noeuds = [
                    (ligne, noeud_de_la_ligne(
                        ligne, simulateur.nb_datanodes,
                        simulateur.correspondance_ip
                    ))
                    for ligne in lignes_par_bloc[block_id]
                ]
            except ValueError:
                continue

            if any(n in simulateur.noeuds_arretes for _, n in lignes_noeuds):
                continue

            if noeud_cible is not None and not any(
                n == noeud_cible for _, n in lignes_noeuds
            ):
                continue

            selection.append((block_id, lignes_noeuds))
            if len(selection) == nombre:
                break

        if len(selection) < nombre:
            raise ValueError(
                f"Seulement {len(selection)} blocs anormaux complets et "
                f"jamais émis sont disponibles pour une injection de {nombre}."
            )

        if heure_injection is None:
            heure_injection = simulateur.heure_simulee()
        resultats = []
        for block_id, lignes_noeuds in selection:
            simulateur.blocs_injectes.add(block_id)
            session_id, trace_id = simulateur.obtenir_session(
                block_id, heure_injection
            )
            for ligne, noeud in lignes_noeuds:
                nom_fichier = (
                    "hdfs-namenode.log" if noeud == "namenode"
                    else "hdfs-datanode.log"
                )
                ecrire_ligne(
                    remplacer_horodatage(ligne, heure_injection, trace_id),
                    Path(dossier_sortie) / noeud,
                    nom_fichier
                )
            resultats.append({
                "block_id": block_id,
                "session_id": session_id,
                "trace_id": trace_id,
                "nombre_lignes": len(lignes_noeuds),
                "_heure_injection": heure_injection,
            })
        return resultats
