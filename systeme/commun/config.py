# Réglages communs, lus dans le fichier .env à la racine du dépôt (copie de .env.example).
# Utilisation : from systeme.commun.config import CONFIG ; CONFIG["X_SESSION_S"]
import os
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]

DEFAUTS = {
    "OPENSEARCH_URL": "http://localhost:9200",
    "PREFIXE_INDEX": "logsentinel",
    "DOSSIER_LOGS": "systeme/donnees_simulees/logs",
    "DOSSIER_MODELES": "systeme/modeles",
    "PORT_API": "8000",
    "PORT_SIMULATEUR": "8100",
    "PORT_COLLECTEUR": "8200",
    "URL_COLLECTEUR": "http://localhost:8200",
    "URL_SIMULATEUR": "http://localhost:8100",
    "X_SESSION_S": "60",
    "TRACE_SILENCE_S": "10",
    "TRACE_ESSAIS": "10",
    "TRACE_PAUSE_S": "1",
    "NB_DATANODES": "3",
    "VITESSE": "10",
    "DEEPLOG_FENETRE": "10",
    "DEEPLOG_TOP_K": "5",
    "ZIP_HDFS_V1": "data/HDFS_v1.zip",
    "ZIP_TRACEBENCH": "data/HDFS_v3_TraceBench.zip",
    "DONNEES_V1": "hdfs_v1/data",
    "DONNEES_V3": "hdfs_v3/data",


    "SEUIL_CONFIANCE": "0.5",
    "SEUIL_HESITATION": "0.15",
}


def _lire_env(chemin):
    valeurs = {}
    if chemin.exists():
        for ligne in chemin.read_text(encoding="utf-8").splitlines():
            ligne = ligne.strip()
            if ligne and not ligne.startswith("#") and "=" in ligne:
                cle, val = ligne.split("=", 1)
                valeurs[cle.strip()] = val.strip()
    return valeurs


CONFIG = {**DEFAUTS, **_lire_env(RACINE / ".env")}
CONFIG.update({k: v for k, v in os.environ.items() if k in DEFAUTS})


def chemin(cle):
    """Chemin absolu pour une entrée de CONFIG relative à la racine du dépôt."""
    p = Path(CONFIG[cle])
    return p if p.is_absolute() else RACINE / p


def index(nom):
    """Nom complet d'un index OpenSearch, par exemple index("alertes") donne logsentinel-alertes."""
    return f"{CONFIG['PREFIXE_INDEX']}-{nom}"
