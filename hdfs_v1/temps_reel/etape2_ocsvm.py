# Étape 2 : One-Class SVM sur les instantanés cumulés de fin de session, pour chaque X.
# Préparation reprise d'Assia (members/assia/one_class_svm.ipynb) : colonnes E1..E30,
# échantillon de 20 000 lignes (np.random.default_rng(42)), StandardScaler ajusté sur l'échantillon,
# score = -score_samples, grille nu {0.001, 0.01, 0.05} x gamma {scale, 0.01, 0.1}.
import sys
import time
import subprocess
import datetime as dt

import numpy as np
import pandas as pd
import joblib
from sklearn.svm import OneClassSVM
from sklearn.preprocessing import StandardScaler

from commun import (charger_blocs, instantanes, seuil, mesures, journal, heure, ajouter_ligne,
                    RESULTATS, MODELES, HDFS_V1, COLONNES_E, GRAINE)

CANDIDATS = [5, 10, 20, 30, 60, 120, 300, 600, 1800, 3600, np.inf]
GRILLE = [(nu, g) for nu in [0.001, 0.01, 0.05] for g in ["scale", 0.01, 0.1]]
HISTO = RESULTATS / "historique_ocsvm.csv"
FICHIER_MODELE = MODELES / "ocsvm_sessions.joblib"

B = charger_blocs()
meta = B["meta"]
split, label = meta["split"].values, meta["label"].values
train_normal = (split == "train") & (label == 0)


def nom_x(X):
    return "infini" if not np.isfinite(X) else str(int(X))


def scores_instantanes(model, scaler, C):
    """Score de chaque instantané ; on ne calcule qu'une fois chaque ligne distincte."""
    u, inv = np.unique(C.astype(np.int16), axis=0, return_inverse=True)
    return -model.score_samples(scaler.transform(u.astype(float)))[inv.ravel()]


def scores_blocs(S, s_inst, garder):
    """Score d'un bloc = maximum sur ses instantanés. garder = masque des blocs voulus."""
    m = garder[S["bloc"]]
    b = S["bloc"][m]
    debut = np.r_[0, np.flatnonzero(b[1:] != b[:-1]) + 1]
    return b[debut], np.maximum.reduceat(s_inst[m], debut), m


def delais(S, s_inst, m, blocs_vises, seuil_val, X):
    """Temps entre la première ligne du bloc et l'alerte (fin de la première session signalée + X)."""
    b, fin, s = S["bloc"][m], S["fin"][m], s_inst[m]
    alerte = s > seuil_val
    vises = np.isin(b, blocs_vises) & alerte
    df = pd.DataFrame({"b": b[vises], "fin": fin[vises]}).groupby("b")["fin"].min()
    return df.values + (X if np.isfinite(X) else 0.0)


def entrainer(S, nu, gamma):
    C_train = S["C"][train_normal[S["bloc"]]].astype(float)
    rng = np.random.default_rng(GRAINE)
    sub = C_train[rng.choice(len(C_train), size=20000, replace=False)]
    scaler = StandardScaler().fit(sub)
    t0 = time.time()
    model = OneClassSVM(nu=nu, gamma=gamma).fit(scaler.transform(sub))
    return model, scaler, time.time() - t0


def evaluer_val(S, model, scaler, X):
    val = split == "val"
    s_inst = scores_instantanes(model, scaler, S["C"][val[S["bloc"]]])
    s_full = np.full(len(S["bloc"]), np.nan)
    s_full[val[S["bloc"]]] = s_inst
    blocs, sb, m = scores_blocs(S, s_full, val)
    y = label[blocs]
    sv = seuil(sb[y == 0])
    pred = sb > sv
    res = mesures(y, pred)
    d = delais(S, s_full, m, blocs[(y == 1) & pred], sv, X)
    return res, sv, d


def boucle_val():
    journal(f"\n## {heure()} Étape 2 : One-Class SVM sur sessions, boucle sur X (val)")
    meilleur_f1 = -1
    for X in CANDIDATS:
        t0 = time.time()
        S = instantanes(B, X)
        n_sess_val = np.bincount(S["bloc"], minlength=len(meta))[split == "val"].mean()
        essais = []
        for nu, g in GRILLE:
            model, scaler, tfit = entrainer(S, nu, g)
            res, sv, d = evaluer_val(S, model, scaler, X)
            essais.append((res["f1"], nu, g, model, scaler, tfit, res, sv, d))
            print(f"  X={nom_x(X)} nu={nu} gamma={g} F1 val={res['f1']}", flush=True)
        f1, nu, g, model, scaler, tfit, res, sv, d = max(essais, key=lambda e: e[0])
        ligne = {"date": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "X": nom_x(X), "nu": nu,
                 "gamma": g, "seuil": sv, **{k + "_val": v for k, v in res.items()},
                 "sessions_par_bloc_val": round(n_sess_val, 3),
                 "n_instantanes_total": len(S["bloc"]),
                 "temps_entrainement_s": round(tfit, 2),
                 "temps_total_X_s": round(time.time() - t0, 1),
                 "delai_median_s": float(np.median(d)) if len(d) else np.nan,
                 "delai_q90_s": float(np.quantile(d, 0.9)) if len(d) else np.nan,
                 "grille_f1": ";".join(f"{e[1]}/{e[2]}:{e[0]}" for e in essais)}
        ajouter_ligne(HISTO, ligne)
        if f1 > meilleur_f1:
            meilleur_f1 = f1
            joblib.dump({"modele": model, "scaler": scaler, "colonnes": COLONNES_E, "seuil": sv,
                         "X": X, "nu": nu, "gamma": g, "date": dt.datetime.now().isoformat()},
                        FICHIER_MODELE)
        journal(f"- X = {nom_x(X)} : F1 val {res['f1']} (précision {res['precision']}, rappel {res['rappel']}), "
                f"nu {nu}, gamma {g}, {n_sess_val:.2f} sessions par bloc, délai médian "
                f"{ligne['delai_median_s']:.0f} s, q90 {ligne['delai_q90_s']:.0f} s, "
                f"entraînement {tfit:.1f} s, {ligne['temps_total_X_s']:.0f} s pour ce X.")


def choix_et_test():
    h = pd.read_csv(HISTO).drop_duplicates("X", keep="last")
    h["Xnum"] = h["X"].replace("infini", "inf").astype(float)
    h = h.sort_values("Xnum")
    best = h["f1_val"].max()
    choisi = h[h["f1_val"] >= best - 0.01].iloc[0]
    X = float(choisi["Xnum"])
    g = choisi["gamma"] if choisi["gamma"] == "scale" else float(choisi["gamma"])
    nu = float(choisi["nu"])
    journal(f"- Meilleur F1 val : {best}. X choisi (le plus petit X à moins de 0,01 du meilleur) : "
            f"{nom_x(X)} s, F1 val {choisi['f1_val']}, nu {nu}, gamma {g}.")

    # Modèle final : on le réentraîne (même graine, même résultat) et il remplace le fichier.
    S = instantanes(B, X)
    model, scaler, tfit = entrainer(S, nu, g)
    res, sv, _ = evaluer_val(S, model, scaler, X)
    assert abs(res["f1"] - choisi["f1_val"]) < 1e-9, "le réentraînement ne redonne pas le même F1 val"
    joblib.dump({"modele": model, "scaler": scaler, "colonnes": COLONNES_E, "seuil": sv, "X": X,
                 "nu": nu, "gamma": g, "date": dt.datetime.now().isoformat()}, FICHIER_MODELE)

    # Test, une seule fois
    test = split == "test"
    t0 = time.time()
    s_full = np.full(len(S["bloc"]), np.nan)
    s_full[test[S["bloc"]]] = scores_instantanes(model, scaler, S["C"][test[S["bloc"]]])
    blocs, sb, m = scores_blocs(S, s_full, test)
    tpred = time.time() - t0
    chemin = RESULTATS / "ocsvm_sessions_test.csv"
    pd.DataFrame({"block_id": meta["block_id"].values[blocs], "score": sb,
                  "pred": (sb > sv).astype(int)}).to_csv(chemin, index=False)
    y = label[blocs]
    pred = sb > sv
    d = delais(S, s_full, m, blocs[(y == 1) & pred], sv, X)
    r = mesures(y, pred)
    pd.DataFrame({"block_id": meta["block_id"].values[blocs[(y == 1) & pred]], "delai_s": d}) \
        .to_csv(RESULTATS / "ocsvm_sessions_test_delais.csv", index=False)
    sortie = subprocess.run([sys.executable, str(HDFS_V1 / "evaluate.py"), "--pred", str(chemin),
                             "--model", f"OCSVM sessions X={nom_x(X)}", "--member", "Temps reel",
                             "--summary", str(RESULTATS / "summary_temps_reel.csv"),
                             "--train-time", str(round(tfit / 60, 3)), "--pred-time", str(round(tpred, 2)),
                             "--machine", "i7-7600U 4 coeurs, 16 Go, CPU"],
                            capture_output=True, text=True, encoding="utf-8")
    print(sortie.stdout, sortie.stderr)
    journal(f"- Test (une seule fois), X = {nom_x(X)} : précision {r['precision']}, rappel {r['rappel']}, "
            f"F1 {r['f1']} (VP {r['VP']}, FP {r['FP']}, FN {r['FN']}). Délai de détection sur les "
            f"anomalies détectées : médiane {np.median(d):.0f} s, q90 {np.quantile(d, 0.9):.0f} s. "
            f"evaluate.py : {'ligne ajoutée' if sortie.returncode == 0 else 'ERREUR ' + sortie.stderr.strip()}.")

    # Instantanés du X final, sauvegardés en parquet
    out = pd.DataFrame(S["C"].astype(np.int16), columns=COLONNES_E)
    out.insert(0, "fin_s", S["fin"])
    out.insert(0, "session", S["session"])
    out.insert(0, "split", split[S["bloc"]])
    out.insert(0, "label", label[S["bloc"]])
    out.insert(0, "block_id", meta["block_id"].values[S["bloc"]])
    out.to_parquet(RESULTATS / f"instantanes_X{nom_x(X)}.parquet", index=False)
    journal(f"- Instantanés du X final sauvegardés : resultats/instantanes_X{nom_x(X)}.parquet ({len(out)} lignes).")


if __name__ == "__main__":
    if "--choix" not in sys.argv:
        boucle_val()
    choix_et_test()
