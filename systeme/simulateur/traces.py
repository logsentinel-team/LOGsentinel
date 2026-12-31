"""Sous-simulateur de traces (SIM-05).

Utilise les données brutes TraceBench pour générer des spans
associés aux sessions HDFS et les rejouer sur l'horloge du cluster.
"""

import csv
import json
import os
import random
import time
from datetime import timedelta, timezone
from pathlib import Path
import threading
_VERROU_FICHIER = threading.Lock()
import hashlib
import pandas as pd
import requests
import re
from systeme.commun.config import CONFIG, chemin


# Configuration
# Les traces TraceBench doivent être extraites à côté du ZIP configuré.
RACINE_TRACEBENCH = chemin("ZIP_TRACEBENCH").with_suffix("") / "tracebench"

# Adresse locale par défaut ; URL_COLLECTEUR peut aussi être fournie
# dans .env ou dans l'environnement Docker (URL complète finissant par /spans).
URL_COLLECTEUR = (
    os.environ.get("URL_COLLECTEUR")
    or CONFIG.get("URL_COLLECTEUR")
    or f"http://localhost:{int(CONFIG['PORT_COLLECTEUR'])}/spans"
)

# Le fichier de secours reste à côté du dossier des logs simulés.
FICHIER_SPANS = chemin("DOSSIER_LOGS").parent / "spans" / "spans.json"

NANOSECONDES_PAR_SECONDE = 1_000_000_000
NANOSECONDES_PAR_MILLISECONDE = 1_000_000

COLONNES = [
    "TaskID",
    "TID",
    "OpName",
    "StartTime",
    "EndTime",
    "HostAddress",
    "HostName",
    "Agent",
    "Description",
]


# 1. Recherche des scénarios anormaux
def lister_scenarios_anormaux(chemin_tracebench=RACINE_TRACEBENCH):
    """Retourne les dossiers AN_* contenant un event.csv."""
    racine = Path(chemin_tracebench)

    if not racine.is_dir():
        raise FileNotFoundError(
            f"Dossier TraceBench introuvable : {racine}"
        )

    return [
        dossier
        for dossier in sorted(racine.glob("AN_*"))
        if (dossier / "event.csv").is_file()
    ]


def selectionner_scenario(type_panne, chemin_tracebench=RACINE_TRACEBENCH):
    """Sélectionne un scénario correspondant au type de panne."""
    if not isinstance(type_panne, str) or not type_panne.strip():
        raise ValueError("Le type de panne ne peut pas être vide.")

    correspondances = [
        dossier
        for dossier in lister_scenarios_anormaux(chemin_tracebench)
        if type_panne.lower() in dossier.name.lower()
    ]

    if not correspondances:
        raise ValueError(
            f"Aucun scénario TraceBench pour : {type_panne}"
        )

    return random.choice(correspondances)


# 2. Chargement des événements bruts
def charger_evenements(chemin):
    """Charge les événements depuis le CSV brut TraceBench."""
    chemin = Path(chemin)
    evenements = []

    with chemin.open("r", encoding="utf-8-sig", newline="") as fichier:
        lecteur = csv.reader(fichier)
        entete = next(lecteur, None)

        if entete != COLONNES:
            raise ValueError(f"En-tête CSV inattendu : {entete}")

        for numero, ligne in enumerate(lecteur, start=2):
            if len(ligne) < 9:
                raise ValueError(
                    f"Ligne {numero} invalide : {len(ligne)} champs"
                )

            evenement = dict(zip(COLONNES[:8], ligne[:8]))
            evenement["Description"] = ",".join(ligne[8:])
            evenements.append(evenement)

    if not evenements:
        raise ValueError(f"Aucun événement dans le fichier : {chemin}")

    return evenements


# 3. Sélection d'une trace par TaskID
def selectionner_trace(type_panne, chemin_tracebench=RACINE_TRACEBENCH):
    """Sélectionne un TaskID contenant au moins une erreur identifiable."""
    scenario = selectionner_scenario(type_panne, chemin_tracebench)
    fichier_csv = scenario / "event.csv"

    df = pd.DataFrame(charger_evenements(fichier_csv))
    df["StartTime"] = pd.to_numeric(df["StartTime"], errors="coerce")
    df["EndTime"] = pd.to_numeric(df["EndTime"], errors="coerce")
    df = df.dropna(subset=["StartTime"])

    if df.empty:
        raise ValueError(
            f"Aucun événement exploitable dans {fichier_csv}"
        )

    groupes = df.groupby("TaskID", sort=False)

    task_ids_anormaux = [
        task_id
        for task_id, groupe in groupes
        if any(
            extraire_erreur(
                evenement.get("Agent"),
                evenement.get("Description")
            ) is not None
            for _, evenement in groupe.iterrows()
        )
    ]

    if not task_ids_anormaux:
        raise ValueError(
            f"Aucun TaskID avec erreur identifiable dans {scenario.name}"
        )

    task_id = random.choice(task_ids_anormaux)

    evenements = groupes.get_group(task_id).copy()
    evenements = evenements.sort_values(
        by="StartTime",
        kind="stable"
    ).reset_index(drop=True)

    return scenario.name, task_id, evenements


# 4. Identification du rôle et de l'erreur
def determiner_role(host_name):
    """Déduit le rôle à partir du nom de machine TraceBench."""
    nom = str(host_name).lower()

    if "namenode" in nom:
        return "namenode"
    if "datanode" in nom:
        return "datanode"
    if "client" in nom:
        return "client"

    return "unknown"


def extraire_erreur(agent, description):
    """Retourne le texte contenant une erreur identifiable."""
    textes = [
        str(valeur)
        for valeur in (agent, description)
        if pd.notna(valeur) and str(valeur).strip()
    ]

    texte = " | ".join(textes)

    mots_erreur = (
        "exception",
        "error",
        "failed",
        "failure",
        "checksum",
        "ioexception",
        "corrupt",
        "corrupted",
        "timeout",
        "timed out",
        "connection reset",
        "connection refused",
        "no live nodes",
    )

    if any(mot in texte.lower() for mot in mots_erreur):
        return texte

    return None


# 5. Construction des spans au format du contrat
def preparer_spans(evenements, trace_id_session, titre_trace):
    """Transforme les événements TraceBench en spans."""
    if (
            not isinstance(trace_id_session, str)
            or not re.fullmatch(r"[0-9A-F]{16}", trace_id_session)
    ):
        raise ValueError(
            "Le trace_id doit contenir exactement 16 caractères "
            "hexadécimaux majuscules."
        )
    if not isinstance(evenements, pd.DataFrame):
        evenements = pd.DataFrame(evenements)

    if evenements.empty:
        raise ValueError("Aucun événement à transformer.")

    evenements = evenements.copy()
    evenements["StartTime"] = pd.to_numeric(
        evenements["StartTime"],
        errors="coerce"
    )
    evenements["EndTime"] = pd.to_numeric(
        evenements["EndTime"],
        errors="coerce"
    )

    evenements = evenements.dropna(subset=["StartTime"])
    evenements = evenements.sort_values(
        "StartTime",
        kind="stable"
    ).reset_index(drop=True)

    spans = []

    for index, evenement in evenements.iterrows():
        debut_source = int(evenement["StartTime"])
        fin_source = evenement["EndTime"]

        if pd.isna(fin_source):
            fin_source = None
        else:
            fin_source = int(fin_source)

        identifiant_source = (
            f"{evenement.get('TaskID', '')}:"
            f"{evenement.get('TID', '')}:"
            f"{index}"
        )

        span_id = hashlib.sha1(
            f"{trace_id_session}:{identifiant_source}".encode("utf-8")
        ).hexdigest()[:16].upper()

        host_name = evenement.get("HostName")
        machine = (
            "unknown" if pd.isna(host_name) else str(host_name)
        )

        agent = evenement.get("Agent")
        agent = None if pd.isna(agent) else str(agent)

        operation = evenement.get("OpName")
        operation = (
            "unknown" if pd.isna(operation) else str(operation)
        )

        duree_ms = None
        if fin_source is not None:
            duree_ms = round(
                max(0, fin_source - debut_source)
                / NANOSECONDES_PAR_MILLISECONDE,
                3
            )

        span = {
            "trace_id": trace_id_session,
            "span_id": span_id,
            "parent_id": None,
            "operation": operation,
            "role": determiner_role(machine),
            "agent": agent,
            "machine": machine,
            "debut": None,
            "fin": None,
            "duree_ms": duree_ms,
            "erreur": extraire_erreur(
                agent,
                evenement.get("Description")
            ),
            "titre_trace": titre_trace,
            "_source_start_ns": debut_source,
            "_source_end_ns": fin_source,
        }

        spans.append(span)

    if spans:
        racine = spans[0]
        racine["parent_id"] = None
        for i in range(1, len(spans)):
            span = spans[i]
            parent = racine
            for candidat in reversed(spans[:i]):
                fin = candidat["_source_end_ns"]
                if fin is None or fin >= span["_source_start_ns"]:
                    parent = candidat
                    break
            span["parent_id"] = parent["span_id"]
    return spans


# 6. Formatage des dates
def formater_date(date):
    """Convertit une date en ISO 8601 UTC."""
    date = date.astimezone(timezone.utc)
    return date.isoformat(timespec="milliseconds").replace("+00:00", "Z")


# 7. Sauvegarde locale des spans
def sauvegarder_spans(spans, chemin=FICHIER_SPANS, ajouter=False):
    """Sauvegarde les spans, avec possibilité de conserver les précédents.

    Tout le cycle lecture -> fusion -> écriture est sous verrou, et
    l'écriture passe par un fichier temporaire : deux traces en parallèle
    ne perdent aucun span et personne ne lit un JSON à moitié écrit.
    """
    chemin = Path(chemin)

    spans_conformes = [
        {
            cle: valeur
            for cle, valeur in span.items()
            if not cle.startswith("_")
        }
        for span in spans
    ]

    with _VERROU_FICHIER:
        chemin.parent.mkdir(parents=True, exist_ok=True)

        spans_existants = []

        if ajouter and chemin.exists():
            try:
                with chemin.open("r", encoding="utf-8") as fichier:
                    spans_existants = json.load(fichier)
            except json.JSONDecodeError:
                spans_existants = []

            if not isinstance(spans_existants, list):
                raise ValueError(
                    "Le fichier spans.json doit contenir une liste."
                )

        spans_fusionnes = {
            span["span_id"]: span
            for span in spans_existants
        }

        for span in spans_conformes:
            spans_fusionnes[span["span_id"]] = span

        temporaire = chemin.with_name(chemin.name + ".tmp")

        with temporaire.open("w", encoding="utf-8") as fichier:
            json.dump(
                list(spans_fusionnes.values()),
                fichier,
                ensure_ascii=False,
                indent=2
            )

        os.replace(temporaire, chemin)


def reinitialiser_fichier_spans(chemin=FICHIER_SPANS):
    """Vide le fichier avant une nouvelle campagne d'injection."""
    chemin = Path(chemin)

    with _VERROU_FICHIER:
        chemin.parent.mkdir(parents=True, exist_ok=True)

        with chemin.open("w", encoding="utf-8") as fichier:
            json.dump([], fichier, ensure_ascii=False, indent=2)


# 8. Envoi au collecteur
def envoyer_span(span, url_collecteur=URL_COLLECTEUR):
    """Envoie un span au collecteur sous forme de liste JSON."""
    span_conforme = {
        cle: valeur
        for cle, valeur in span.items()
        if not cle.startswith("_")
    }

    try:
        reponse = requests.post(
            url_collecteur,
            json=[span_conforme],
            timeout=5
        )
        reponse.raise_for_status()
        return True

    except requests.RequestException as erreur:
        print(f"[SIM-05] Erreur collecteur : {erreur}")
        return False


# 9. Rejeu selon l'horloge du cluster
def _attendre_heure(simulateur, heure_cible, generation=None):
    """Attend l'heure du cluster.

    Retourne False si le rejeu doit s'arrêter : simulateur arrêté ou
    réinitialisé (la génération a changé). Le test est fait même quand
    l'état est déjà "arrete", ce qui est le cas juste après un reset.
    """
    while True:
        if simulateur.etat == "arrete" or (
            generation is not None and simulateur.generation != generation
        ):
            return False

        if simulateur.etat == "pause":
            time.sleep(0.01)
            continue

        if simulateur.heure_simulee() >= heure_cible:
            return True

        time.sleep(0.01)


def _recaler_spans(spans, heure_depart):
    """Calcule debut/fin sur l'horloge du cluster et l'heure d'envoi.

    Un span est envoyé quand il se termine (sa fin), ou à son début si
    sa fin est inconnue. Le span racine part en dernier : la trace n'est
    donc jamais vue comme complète avant l'arrivée des autres spans.
    """
    premier_instant = min(s["_source_start_ns"] for s in spans)
    recales = []

    for span in spans:
        instant_source = span["_source_start_ns"]

        decalage_secondes = (
            instant_source - premier_instant
        ) / NANOSECONDES_PAR_SECONDE

        heure_debut = heure_depart + timedelta(seconds=decalage_secondes)

        span_recale = span.copy()
        span_recale["debut"] = formater_date(heure_debut)

        fin_source = span["_source_end_ns"]

        if fin_source is not None:
            duree_secondes = max(
                0,
                fin_source - instant_source
            ) / NANOSECONDES_PAR_SECONDE

            heure_fin = heure_debut + timedelta(seconds=duree_secondes)
            span_recale["fin"] = formater_date(heure_fin)
            span_recale["_heure_envoi"] = heure_fin
        else:
            span_recale["fin"] = None
            span_recale["_heure_envoi"] = heure_debut

        recales.append(span_recale)

    derniere_heure = max(s["_heure_envoi"] for s in recales)

    for span in recales:
        if span["parent_id"] is None and span["fin"] is not None:
            span["_heure_envoi"] = derniere_heure

    # Tri stable ; à heure égale, la racine passe après les autres.
    recales.sort(key=lambda s: (s["_heure_envoi"], s["parent_id"] is None))

    return recales


def rejouer_trace(spans, simulateur, url_collecteur=URL_COLLECTEUR,
                  mode_fichier=False, ajouter_fichier=False,
                  heure_depart=None, generation=None):
    """Rejoue les spans d'une trace sur l'horloge du cluster."""
    if not spans:
        return 0

    if heure_depart is None:
        heure_depart = simulateur.heure_simulee()

    spans_recales = _recaler_spans(spans, heure_depart)

    if mode_fichier:
        with simulateur.verrou:
            if (
                generation is not None
                and simulateur.generation != generation
            ):
                return 0

            sauvegarder_spans(spans_recales, ajouter=ajouter_fichier)

        print(
            f"[SIM-05] {len(spans_recales)} spans sauvegardés "
            f"dans : {FICHIER_SPANS}"
        )
        return len(spans_recales)

    nombre_envoye = 0
    spans_non_envoyes = []
    echecs_consecutifs = 0

    for index, span in enumerate(spans_recales):
        # Collecteur absent : on ne boucle pas, on garde le reste en secours.
        if echecs_consecutifs >= 3:
            spans_non_envoyes.extend(spans_recales[index:])
            break

        if not _attendre_heure(simulateur, span["_heure_envoi"], generation):
            # Arrêt ou reset : on abandonne SANS rien réécrire dans spans.json.
            print("[SIM-05] Rejeu interrompu (arrêt ou réinitialisation).")
            return nombre_envoye

        if envoyer_span(span, url_collecteur):
            nombre_envoye += 1
            echecs_consecutifs = 0
        else:
            spans_non_envoyes.append(span)
            echecs_consecutifs += 1

    if spans_non_envoyes:
        # Sous le verrou du simulateur : un reset ne peut pas passer entre
        # le test de génération et l'écriture.
        with simulateur.verrou:
            if generation is None or simulateur.generation == generation:
                sauvegarder_spans(spans_non_envoyes, ajouter=True)
                print(
                    f"[SIM-05] {len(spans_non_envoyes)} spans "
                    "sauvegardés localement car non envoyés."
                )

    print(f"[SIM-05] Spans envoyés : {nombre_envoye}")
    print(
        f"[SIM-05] Spans sauvegardés en secours : "
        f"{len(spans_non_envoyes)}"
    )

    return nombre_envoye


# 10. Point d'entrée SIM-05 (en deux étapes)
def preparer_trace_anormale(type_panne):
    """Étape 1 : choisit la trace TraceBench à rejouer.

    C'est ici que tout ce qui peut échouer échoue (type de panne sans
    scénario, dossier TraceBench absent, trace inutilisable). À appeler
    AVANT d'écrire la moindre ligne de log.
    """
    if not isinstance(type_panne, str) or not type_panne.strip():
        raise ValueError("Le type de panne ne peut pas être vide.")

    nom_scenario, task_id, evenements = selectionner_trace(type_panne)

    titre = evenements.iloc[0]["OpName"]  # opération du span racine
    titre = "trace" if pd.isna(titre) else str(titre)

    # Essai à blanc : détecte tout de suite un événement inutilisable.
    preparer_spans(evenements, "0" * 16, titre_trace=titre)

    return {
        "type_panne": type_panne,
        "scenario": nom_scenario,
        "task_id": task_id,
        "evenements": evenements,
        "titre": titre,
    }


def lancer_trace_anormale(choix, session_id, trace_id_session, simulateur,
                          url_collecteur=URL_COLLECTEUR, mode_fichier=False,
                          ajouter_fichier=False, heure_depart=None,
                          en_arriere_plan=True, generation=None):
    """Étape 2 : lie la session à la trace choisie et lance le rejeu."""
    if not session_id:
        raise ValueError("La session HDFS est obligatoire.")

    if not trace_id_session:
        raise ValueError("Le trace_id de session est obligatoire.")

    if generation is None:
        generation = simulateur.generation

    with simulateur.verrou:
        if simulateur.generation != generation:
            print("[SIM-05] Réinitialisation : trace ignorée.")
            return 0

        trace_id_associe = simulateur.associer_trace_anormale(
            session_id,
            choix["task_id"]
        )

    if trace_id_associe != trace_id_session:
        raise ValueError(
            "Le trace_id associé à la session ne correspond pas "
            "au trace_id fourni."
        )

    print(f"[SIM-05] Session : {session_id}")
    print(f"[SIM-05] Type de panne : {choix['type_panne']}")
    print(f"[SIM-05] Trace ID : {trace_id_session}")
    print(f"[SIM-05] Scénario : {choix['scenario']}")
    print(f"[SIM-05] TaskID source : {choix['task_id']}")
    print(f"[SIM-05] Nombre d'événements : {len(choix['evenements'])}")

    spans = preparer_spans(
        choix["evenements"],
        trace_id_session,
        titre_trace=choix["titre"]
    )

    def cible():
        try:
            rejouer_trace(spans, simulateur, url_collecteur, mode_fichier,
                          ajouter_fichier, heure_depart, generation)
        except Exception as erreur:
            print(f"[SIM-05] Erreur rejeu : {erreur!r}")

    if en_arriere_plan and not mode_fichier:
        threading.Thread(target=cible, daemon=True).start()
        return len(spans)

    return rejouer_trace(spans, simulateur, url_collecteur, mode_fichier,
                         ajouter_fichier, heure_depart, generation)


def simuler_trace_anormale(type_panne, session_id, trace_id_session, simulateur,
                           url_collecteur=URL_COLLECTEUR, mode_fichier=False,
                           ajouter_fichier=False, heure_depart=None,
                           en_arriere_plan=True):
    """Version en une étape (compatibilité) : préparer puis lancer."""
    choix = preparer_trace_anormale(type_panne)

    return lancer_trace_anormale(
        choix, session_id, trace_id_session, simulateur,
        url_collecteur=url_collecteur, mode_fichier=mode_fichier,
        ajouter_fichier=ajouter_fichier, heure_depart=heure_depart,
        en_arriere_plan=en_arriere_plan,
    )