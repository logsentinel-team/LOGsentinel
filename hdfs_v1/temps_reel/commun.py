# Outils communs aux scripts du mode temps réel.
# Les blocs sont toujours rangés dans l'ordre de counts.parquet (étiquettes et découpage viennent de là).
import sys
import io
import zipfile
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
HDFS_V1 = ICI.parent
DEPOT = HDFS_V1.parent
sys.path.insert(0, str(HDFS_V1))
from donnees import charger_compteurs, charger_sequences, seuil, COLONNES_E, GRAINE  # noqa: E402

RESULTATS = ICI / "resultats"
FIGURES = ICI / "figures"
MODELES = ICI / "modeles"
CACHE = ICI / "cache"          # fichiers temporaires, supprimés à la fin
TRACES_CSV = DEPOT / "data" / "HDFS_v1" / "Event_traces.csv"
TRACES_ZIP = DEPOT / "data" / "HDFS_v1.zip"
JOURNAL = ICI / "journal.md"
for d in (RESULTATS, FIGURES, MODELES, CACHE):
    d.mkdir(exist_ok=True)


def heure():
    return dt.datetime.now().strftime("%H:%M")


def journal(texte):
    """Ajoute des lignes au journal et les affiche."""
    with open(JOURNAL, "a", encoding="utf-8") as f:
        f.write(texte.rstrip() + "\n")
    print(texte, flush=True)


def lire_traces():
    """Event_traces.csv : depuis data/HDFS_v1, sinon directement dans le zip."""
    cols = ["BlockId", "Features", "TimeInterval"]
    if TRACES_CSV.exists():
        return pd.read_csv(TRACES_CSV, usecols=cols)
    with zipfile.ZipFile(TRACES_ZIP) as z:
        with z.open("preprocessed/Event_traces.csv") as f:
            return pd.read_csv(io.BytesIO(f.read()), usecols=cols)


def _vers_liste(s, enlever=""):
    s = s.strip()[1:-1]
    if enlever:
        s = s.replace(enlever, "")
    return s.split(",") if s else []


def charger_blocs():
    """Renvoie un dict de tableaux à plat, dans l'ordre de counts.parquet :
    meta (block_id, label, split, E1..E30), ev (événements à plat), t (temps écoulé depuis la
    première ligne du bloc, pour chaque ligne), debut et n (position et longueur de chaque bloc)."""
    cache = CACHE / "blocs.npz"
    meta = charger_compteurs()
    if cache.exists():
        z = np.load(cache)
        return {"meta": meta, "ev": z["ev"], "t": z["t"], "debut": z["debut"], "n": z["n"]}
    tr = lire_traces().set_index("BlockId").loc[meta["block_id"].values]
    evs = [np.array(_vers_liste(s, "E"), dtype=np.int8) for s in tr["Features"].values]
    gaps = [np.array(_vers_liste(s), dtype=np.float64) for s in tr["TimeInterval"].values]
    n = np.array([len(e) for e in evs], dtype=np.int64)
    debut = np.concatenate([[0], np.cumsum(n)[:-1]])
    ev = np.concatenate(evs)
    t = np.concatenate([np.concatenate([[0.0], np.cumsum(g)]) if len(g) == len(e) - 1
                        else np.full(len(e), np.nan) for e, g in zip(evs, gaps)])
    np.savez(cache, ev=ev, t=t, debut=debut, n=n)
    return {"meta": meta, "ev": ev, "t": t, "debut": debut, "n": n}


def instantanes(B, X):
    """Découpe chaque bloc en sessions (nouvelle session si l'écart avec la ligne précédente
    dépasse X secondes) et renvoie, pour chaque fin de session :
    bloc (indice du bloc), session (numéro 1, 2, ...), fin (temps écoulé à la fin de la session),
    C (compteurs cumulés E1..E30 depuis le début du bloc, int32)."""
    ev, t, debut, n = B["ev"], B["t"], B["debut"], B["n"]
    N = len(ev)
    dernier = np.zeros(N, dtype=bool)
    dernier[debut + n - 1] = True
    if np.isfinite(X):
        ecart_suivant = np.empty(N)
        ecart_suivant[:-1] = t[1:] - t[:-1]
        ecart_suivant[-1] = 0
        coupe = dernier | (ecart_suivant > X)
    else:
        coupe = dernier
    pos = np.flatnonzero(coupe)
    bloc = np.repeat(np.arange(len(n)), n)[pos]
    # numéro de session dans le bloc
    premier = np.r_[True, bloc[1:] != bloc[:-1]]
    idx = np.arange(len(pos))
    session = idx - np.maximum.accumulate(np.where(premier, idx, 0)) + 1
    C = np.empty((len(pos), 30), dtype=np.int32)
    avant = debut[bloc] - 1                       # position juste avant le début du bloc
    for e in range(1, 31):
        c = np.cumsum(ev == e, dtype=np.int32)
        C[:, e - 1] = c[pos] - np.where(avant >= 0, c[np.maximum(avant, 0)], 0)
    return {"bloc": bloc, "session": session.astype(np.int32), "fin": t[pos], "C": C}


def mesures(y, pred):
    y, pred = np.asarray(y).astype(int), np.asarray(pred).astype(int)
    vp = int(((y == 1) & (pred == 1)).sum())
    fp = int(((y == 0) & (pred == 1)).sum())
    fn = int(((y == 1) & (pred == 0)).sum())
    p = vp / (vp + fp) if vp + fp else 0.0
    r = vp / (vp + fn) if vp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 4), "rappel": round(r, 4), "f1": round(f1, 4),
            "VP": vp, "FP": fp, "FN": fn}


def ajouter_ligne(chemin, ligne):
    chemin = Path(chemin)
    tab = pd.read_csv(chemin) if chemin.exists() else pd.DataFrame()
    tab = pd.concat([tab, pd.DataFrame([ligne])], ignore_index=True)
    tab.to_csv(chemin, index=False)
