# Étape 7 : figures F1 val selon X et délai médian selon X (depuis resultats/historique_ocsvm.csv).
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from commun import RESULTATS, FIGURES

h = pd.read_csv(RESULTATS / "historique_ocsvm.csv").drop_duplicates("X", keep="last")
fini = h[h["X"] != "infini"].assign(x=lambda d: d["X"].astype(float)).sort_values("x")
inf = h[h["X"] == "infini"]

for col, nom, fichier in [("f1_val", "F1 sur val", "f1_selon_x.png"),
                          ("delai_median_s", "délai médian de détection (s)", "delai_selon_x.png")]:
    plt.figure(figsize=(7, 4))
    plt.plot(fini["x"], fini[col], "o-", color="#4a72b0", label="sessions de X secondes")
    if len(inf):
        plt.axhline(float(inf[col].iloc[0]), color="grey", ls="--", label="bloc entier (X infini)")
    plt.xscale("log")
    plt.xlabel("X : pause qui termine une session (secondes, échelle log)")
    plt.ylabel(nom)
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(FIGURES / fichier, dpi=120)
    plt.close()
print("figures écrites")
