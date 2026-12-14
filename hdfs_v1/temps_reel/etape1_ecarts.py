# Étape 1 : distribution des écarts entre lignes consécutives d'un même bloc (blocs normaux de train).
import json

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from commun import charger_blocs, journal, heure, RESULTATS, FIGURES

B = charger_blocs()
meta, t, debut, n = B["meta"], B["t"], B["debut"], B["n"]
ok = ((meta["split"] == "train") & (meta["label"] == 0)).values
bloc = np.repeat(np.arange(len(n)), n)
pas_premiere = np.ones(len(t), dtype=bool)
pas_premiere[debut] = False
ecarts = (t - np.r_[0.0, t[:-1]])[pas_premiere & ok[bloc]]
duree = t[debut + n - 1][ok]

qs = [50, 75, 90, 95, 99, 99.9]
dist = {"n_ecarts": int(len(ecarts)), "part_nuls": float((ecarts == 0).mean()),
        "quantiles": {str(q): float(np.percentile(ecarts, q)) for q in qs},
        "max": float(ecarts.max()),
        "part_depasse": {str(x): float((ecarts > x).mean()) for x in
                         [1, 2, 5, 10, 20, 30, 60, 120, 300, 600, 1800, 3600]},
        "blocs_avec_au_moins_un_ecart_depasse": {},
        "duree_bloc_quantiles": {str(q): float(np.percentile(duree, q)) for q in [50, 90, 99]}}
# part des blocs normaux de train qui ont au moins une coupure pour chaque X
ecart_ligne = np.r_[0.0, np.diff(t)]
ecart_ligne[debut] = 0
for x in [1, 2, 5, 10, 20, 30, 60, 120, 300, 600, 1800, 3600]:
    a = np.zeros(len(n), dtype=bool)
    np.logical_or.at(a, bloc, ecart_ligne > x)
    dist["blocs_avec_au_moins_un_ecart_depasse"][str(x)] = float(a[ok].mean())
json.dump(dist, open(RESULTATS / "ecarts.json", "w"), indent=2)

pos = ecarts[ecarts > 0]
plt.figure(figsize=(8, 4.5))
plt.hist(pos, bins=np.logspace(0, np.log10(pos.max()) + 0.05, 60), color="#4a72b0")
plt.xscale("log")
plt.yscale("log")
for x in [1, 10, 60, 600, 3600]:
    plt.axvline(x, color="grey", lw=0.6, ls="--")
plt.xlabel("écart entre deux lignes du même bloc (secondes, échelle log)")
plt.ylabel("nombre d'écarts (échelle log)")
plt.title(f"Blocs normaux de train : {len(ecarts)} écarts, dont {dist['part_nuls']:.1%} nuls (non dessinés)")
plt.tight_layout()
plt.savefig(FIGURES / "ecarts.png", dpi=120)

q = dist["quantiles"]
lignes = "\n".join(f"  - X = {x} s : {dist['part_depasse'][x]:.2%} des écarts dépassent X, "
                   f"{dist['blocs_avec_au_moins_un_ecart_depasse'][x]:.1%} des blocs ont au moins une coupure"
                   for x in dist["part_depasse"])
journal(f"""
## {heure()} Étape 1 : mesure des écarts (blocs normaux de train)
- {len(ecarts)} écarts. Part des écarts nuls : {dist['part_nuls']:.2%}. Résolution des temps : la seconde.
- Quantiles (s) : 50 % = {q['50']:g}, 75 % = {q['75']:g}, 90 % = {q['90']:g}, 95 % = {q['95']:g}, 99 % = {q['99']:g}, 99,9 % = {q['99.9']:g}. Maximum : {dist['max']:g}.
- Durée des blocs (s) : médiane {dist['duree_bloc_quantiles']['50']:g}, 90 % {dist['duree_bloc_quantiles']['90']:g}, 99 % {dist['duree_bloc_quantiles']['99']:g}.
{lignes}
- Figure : figures/ecarts.png, détail dans resultats/ecarts.json.
""")
