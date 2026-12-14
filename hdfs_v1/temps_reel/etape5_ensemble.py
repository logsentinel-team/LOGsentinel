# Étape 5 : couches ensemble sur test, sans nouveau réglage.
# Un bloc est signalé si au moins une des couches retenues le signale. Le moment de l'alerte est le
# plus tôt parmi les couches qui le signalent.
import numpy as np
import pandas as pd

from commun import charger_compteurs, mesures, journal, heure, RESULTATS

meta = charger_compteurs()
test = meta[meta["split"] == "test"][["block_id", "label"]].set_index("block_id")

R = pd.read_csv(RESULTATS / "regles_test_delais.csv", dtype={"block_id": str}).set_index("block_id")
D = pd.read_csv(RESULTATS / "deeplog_test_delais.csv", dtype={"block_id": str}).set_index("block_id")
O = pd.read_csv(RESULTATS / "ocsvm_sessions_test.csv", dtype={"block_id": str}).set_index("block_id")
Od = pd.read_csv(RESULTATS / "ocsvm_sessions_test_delais.csv", dtype={"block_id": str}).set_index("block_id")

df = test.copy()
df["R"] = R["pred"].reindex(df.index).astype(bool)
df["D"] = D["pred"].reindex(df.index).astype(bool)
df["O"] = O["pred"].reindex(df.index).astype(bool)
df["tR"] = np.where(df["R"], R["t_alerte_s"].reindex(df.index), np.nan)
df["tD"] = np.where(df["D"], D["t_premiere_surprise_s"].reindex(df.index), np.nan)
df["tO"] = np.where(df["O"], Od["delai_s"].reindex(df.index), np.nan)   # connu pour les anomalies détectées

noms = {"R": "règles", "D": "DeepLog", "O": "OCSVM sessions"}
combis = [["R"], ["D"], ["O"], ["R", "D", "O"], ["R", "O"], ["D", "O"], ["R", "D"]]
lignes = []
for c in combis:
    pred = df[c].any(axis=1).values
    r = mesures(df["label"].values, pred)
    t = df[["t" + k for k in c]].min(axis=1).values[(df["label"].values == 1) & pred]
    lignes.append({"couches": " + ".join(noms[k] for k in c), **r,
                   "alertes": int(pred.sum()),
                   "delai_median_s": float(np.nanmedian(t)) if len(t) else np.nan,
                   "delai_q90_s": float(np.nanquantile(t, 0.9)) if len(t) else np.nan})
tab = pd.DataFrame(lignes)
tab.to_csv(RESULTATS / "couches_ensemble.csv", index=False)
print(tab.to_string(index=False))
journal(f"\n## {heure()} Étape 5 : couches ensemble (test, réglages de val, aucun nouveau réglage)\n" +
        "\n".join(f"- {l['couches']} : précision {l['precision']}, rappel {l['rappel']}, F1 {l['f1']}, "
                  f"délai médian {l['delai_median_s']:.0f} s, q90 {l['delai_q90_s']:.0f} s." for l in lignes) +
        "\n- Tableau : resultats/couches_ensemble.csv. Ces F1 sont calculés par le script (même formule "
        "qu'evaluate.py), seules les couches seules sont passées par evaluate.py.")
