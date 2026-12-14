# Étape 4 : règles de la couche 1 (à chaque ligne) et références pour l'explication.
# Une règle se déclenche à une ligne si l'événement de la ligne n'a jamais été vu dans un bloc normal
# de train, ou si son compte cumulé depuis le début du bloc dépasse le maximum normal.
import sys
import json
import subprocess

import numpy as np
import pandas as pd
import joblib

from commun import (charger_blocs, instantanes, mesures, journal, heure, RESULTATS, MODELES, HDFS_V1,
                    COLONNES_E)

B = charger_blocs()
meta, ev, t, debut, n = B["meta"], B["ev"], B["t"], B["debut"], B["n"]
split, label = meta["split"].values, meta["label"].values
tn = (split == "train") & (label == 0)
X = joblib.load(MODELES / "ocsvm_sessions.joblib")["X"]
nom_x = "infini" if not np.isfinite(X) else str(int(X))

# 1 et 2 : jamais vus et maximum normal (le maximum des compteurs cumulés est le compte final du bloc)
maxi = meta.loc[tn, COLONNES_E].max()
jamais = [c for c in COLONNES_E if maxi[c] == 0]
regles = {"source": "blocs normaux de train", "jamais_vus_en_normal": jamais,
          "max_normal": {c: int(maxi[c]) for c in COLONNES_E},
          "regle": "alerte à la ligne où un événement jamais vu apparaît, ou dès que le compte cumulé "
                   "d'un événement dépasse son maximum normal"}
json.dump(regles, open(RESULTATS / "regles_couche1.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)

# 3 : médianes par numéro de session dans les instantanés normaux du X choisi
S = instantanes(B, X)
m = tn[S["bloc"]]
num = np.minimum(S["session"][m], 4)
C = pd.DataFrame(S["C"][m], columns=COLONNES_E)
C["session"] = np.where(num == 4, "4 et plus", num.astype(str))
med = C.groupby("session")[COLONNES_E].median()
nb = C["session"].value_counts()
refs = {"X": nom_x, "source": f"instantanés cumulés des blocs normaux de train, X = {nom_x} s",
        "medianes_par_session": {s: {c: float(med.loc[s, c]) for c in COLONNES_E} for s in med.index},
        "nombre_instantanes": {s: int(nb[s]) for s in med.index},
        "exemple": "E26 : 0 fois, contre {mediane} d'habitude à la session {s}"}
json.dump(refs, open(RESULTATS / "references_explication.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)

# Évaluation des règles seules
lim = np.r_[0, maxi.values]                                  # lim[e] = maximum normal de Ee
bloc = np.repeat(np.arange(len(n)), n)
rang = pd.DataFrame({"b": bloc, "e": ev}).groupby(["b", "e"]).cumcount().values + 1   # compte cumulé
declenche = rang > lim[ev]
nb_decl = np.bincount(bloc, weights=declenche, minlength=len(n))
pos = np.where(declenche, np.arange(len(ev)), len(ev))
prem = np.full(len(n), len(ev))
np.minimum.at(prem, bloc, pos)
t_alerte = np.where(prem < len(ev), t[np.minimum(prem, len(ev) - 1)], np.nan)

lignes = []
for part in ["val", "test"]:
    s = split == part
    pred = nb_decl[s] > 0
    r = mesures(label[s], pred)
    d = t_alerte[s][(label[s] == 1) & pred]
    lignes.append({"partie": part, **r, "delai_median_s": float(np.median(d)) if len(d) else np.nan,
                   "delai_q90_s": float(np.quantile(d, 0.9)) if len(d) else np.nan})
pd.DataFrame(lignes).to_csv(RESULTATS / "regles_evaluation.csv", index=False)

s = split == "test"
chemin = RESULTATS / "regles_test.csv"
pd.DataFrame({"block_id": meta["block_id"].values[s], "score": nb_decl[s],
              "pred": (nb_decl[s] > 0).astype(int)}).to_csv(chemin, index=False)
pd.DataFrame({"block_id": meta["block_id"].values[s], "pred": (nb_decl[s] > 0).astype(int),
              "t_alerte_s": t_alerte[s]}).to_csv(RESULTATS / "regles_test_delais.csv", index=False)
sortie = subprocess.run([sys.executable, str(HDFS_V1 / "evaluate.py"), "--pred", str(chemin),
                         "--model", "Regles couche 1", "--member", "Temps reel",
                         "--summary", str(RESULTATS / "summary_temps_reel.csv"),
                         "--machine", "i7-7600U 4 coeurs, 16 Go, CPU"],
                        capture_output=True, text=True, encoding="utf-8")
print(sortie.stdout, sortie.stderr)

v, te = lignes
ex = ", ".join(f"{c} {int(maxi[c])}" for c in COLONNES_E if maxi[c] > 0)
journal(f"""
## {heure()} Étape 4 : règles de la couche 1
- Événements jamais vus dans un bloc normal de train : {", ".join(jamais)}.
- Maximum normal par événement : {ex}.
- Médianes par numéro de session (X = {nom_x} s) calculées sur {int(m.sum())} instantanés normaux de train : resultats/references_explication.json.
- Règles seules sur val : précision {v['precision']}, rappel {v['rappel']}, F1 {v['f1']}, délai médian {v['delai_median_s']:.0f} s, q90 {v['delai_q90_s']:.0f} s.
- Règles seules sur test : précision {te['precision']}, rappel {te['rappel']}, F1 {te['f1']}, délai médian {te['delai_median_s']:.0f} s, q90 {te['delai_q90_s']:.0f} s. evaluate.py : {'ligne ajoutée' if sortie.returncode == 0 else 'ERREUR ' + sortie.stderr.strip()}.
- Les règles n'ont aucun réglage : rien n'est choisi sur val, val sert seulement à les décrire.
""")
