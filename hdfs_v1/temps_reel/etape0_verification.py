# Étape 0 : vérifie que Event_traces.csv (Features, TimeInterval) correspond à sequences.parquet
# et à counts.parquet, puis prépare le cache des temps (cache/blocs.npz).
import numpy as np

from commun import charger_blocs, charger_sequences, journal, heure, COLONNES_E

B = charger_blocs()
meta, ev, t, debut, n = B["meta"], B["ev"], B["t"], B["debut"], B["n"]
seq = charger_sequences().set_index("block_id").loc[meta["block_id"].values]

diff_ordre = 0
for i, s in enumerate(seq["events"].values):
    if len(s) != n[i] or not np.array_equal(ev[debut[i]:debut[i] + n[i]], s):
        diff_ordre += 1
temps_absents = int(np.isnan(t[debut]).sum())

# Comptes recalculés à partir des traces, comparés à counts.parquet
bloc = np.repeat(np.arange(len(n)), n)
C = np.zeros((len(n), 31), dtype=np.int64)
np.add.at(C, (bloc, ev.astype(np.int64)), 1)
diff_comptes = int((C[:, 1:] != meta[COLONNES_E].values).any(axis=1).sum())
lab_seq = int((seq["label"].values != meta["label"].values).sum())
split_seq = int((seq["split"].values != meta["split"].values).sum())

journal(f"""
## {heure()} Étape 0 : vérification des traces
- {len(n)} blocs, {len(ev)} lignes au total.
- Blocs dont Features diffère de events de sequences.parquet (longueur, ordre ou numéro) : {diff_ordre}.
- Blocs dont TimeInterval n'a pas la longueur n moins 1 : {temps_absents}.
- Blocs dont les comptes recalculés diffèrent de E1 à E30 de counts.parquet : {diff_comptes}.
- Étiquettes et découpage identiques entre sequences.parquet et counts.parquet : {lab_seq == 0 and split_seq == 0}.
- Événement le plus grand vu dans les traces : E{int(ev.max())}.
- Conclusion : {"la correspondance est exacte, les temps de TimeInterval peuvent être utilisés." if diff_ordre == 0 and temps_absents == 0 else "écarts trouvés, voir ci-dessus."}
""")
