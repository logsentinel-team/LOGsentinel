# Étape 3 : DeepLog corrigé, reproductible de bout en bout.
# Numéros : 0 = remplissage, 1 à 30 = événements E1..E30, 31 = fin de suite.
# Pour un bloc e1..en, on prédit chacun des n+1 jetons (e1..en puis la fin) à partir des
# W jetons précédents du même bloc (complétés à gauche par des 0).
# Entraînement sur tous les blocs normaux de train : les fenêtres identiques sont regroupées avec
# leur nombre d'apparitions et tirées en proportion (même principe que WeightedRandomSampler).
import sys
import json
import time
import subprocess
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from commun import (charger_blocs, seuil, mesures, journal, heure, ajouter_ligne,  # noqa: E402
                    RESULTATS, MODELES, HDFS_V1, GRAINE)

CONFIG = {"fenetre": 10, "embedding": 32, "cachee": 64, "couches": 2, "lr": 1e-3, "batch": 2048,
          "epoques_max": 20, "patience": 3, "fenetres_par_epoque_max": None,
          "top_k_essayes": [5, 7, 9, 11], "scores_essayes": ["nombre", "part"]}
FIN, NCLASSES = 31, 32
LIMITE_EPOQUE_S = 15 * 60
PLAFOND = 3_000_000
HISTO = RESULTATS / "historique_deeplog.csv"

torch.manual_seed(GRAINE)
np.random.seed(GRAINE)


class DeepLog(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.emb = nn.Embedding(NCLASSES, c["embedding"], padding_idx=0)
        self.lstm = nn.LSTM(c["embedding"], c["cachee"], c["couches"], batch_first=True)
        self.out = nn.Linear(c["cachee"], NCLASSES)

    def forward(self, x):
        h, _ = self.lstm(self.emb(x))
        return self.out(h[:, -1])


def fenetres(B, masque_blocs, W):
    """Toutes les fenêtres des blocs choisis. Renvoie X (m x W, int8), y (m), proprietaire
    (indice du bloc), position (0..n, n = fin)."""
    ev, debut, n = B["ev"], B["debut"], B["n"]
    blocs = np.flatnonzero(masque_blocs)
    morceaux, owners, positions = [], [], []
    taille = n[blocs] + 1 + W
    pdebut = np.r_[0, np.cumsum(taille)[:-1]]
    arr = np.zeros(taille.sum(), dtype=np.int8)
    for k, b in enumerate(blocs):
        p = pdebut[k] + W
        arr[p:p + n[b]] = ev[debut[b]:debut[b] + n[b]]
        arr[p + n[b]] = FIN
    m = n[blocs] + 1
    owners = np.repeat(blocs, m)
    positions = np.arange(m.sum()) - np.repeat(np.r_[0, np.cumsum(m)[:-1]], m)
    starts = np.repeat(pdebut, m) + positions
    vue = np.lib.stride_tricks.sliding_window_view(arr, W + 1)
    paires = vue[starts]
    return paires[:, :W], paires[:, W], owners, positions


def regrouper(Xw, y):
    """Paires (fenêtre, cible) distinctes et leur nombre d'apparitions."""
    paires = np.ascontiguousarray(np.column_stack([Xw, y]).astype(np.int8))
    u, inv, cnt = np.unique(paires, axis=0, return_inverse=True, return_counts=True)
    return u[:, :-1], u[:, -1], cnt, inv.ravel()


@torch.no_grad()
def logits_de(model, Xu, bs=65536):
    model.eval()
    out = [model(torch.from_numpy(Xu[i:i + bs].astype(np.int64))) for i in range(0, len(Xu), bs)]
    return torch.cat(out)


def perte_ponderee(model, Xu, yu, cnt):
    lg = logits_de(model, Xu)
    l = nn.functional.cross_entropy(lg, torch.from_numpy(yu.astype(np.int64)), reduction="none")
    return float((l.numpy() * cnt).sum() / cnt.sum())


def rangs(model, Xu, yu):
    """Rang de la vraie cible parmi les sorties (0 = la plus probable), remplissage exclu."""
    lg = logits_de(model, Xu)
    lg[:, 0] = -np.inf
    vrai = lg.gather(1, torch.from_numpy(yu.astype(np.int64))[:, None])
    return (lg > vrai).sum(1).numpy()


def entrainer(B, meta):
    W = CONFIG["fenetre"]
    tn = ((meta["split"] == "train") & (meta["label"] == 0)).values
    vn = ((meta["split"] == "val") & (meta["label"] == 0)).values
    Xw, y, _, _ = fenetres(B, tn, W)
    Xu, yu, cnt, _ = regrouper(Xw, y)
    total = len(y)
    del Xw, y
    Xv, yv, _, _ = fenetres(B, vn, W)
    Xvu, yvu, cntv, _ = regrouper(Xv, yv)
    del Xv, yv
    journal(f"- Fenêtres de train (blocs normaux) : {total}, dont {len(yu)} paires distinctes. "
            f"Fenêtres normales de val pour l'arrêt anticipé : {cntv.sum()} ({len(yvu)} distinctes).")

    model = DeepLog(CONFIG)
    opt = torch.optim.Adam(model.parameters(), lr=CONFIG["lr"])
    g = torch.Generator().manual_seed(GRAINE)
    poids = torch.from_numpy(cnt.astype(np.float64))
    Xt, yt = torch.from_numpy(Xu.astype(np.int64)), torch.from_numpy(yu.astype(np.int64))
    meilleure, etat, attente, n_par_epoque = np.inf, None, 0, total
    t_debut = time.time()
    for ep in range(1, CONFIG["epoques_max"] + 1):
        t0 = time.time()
        model.train()
        idx = torch.multinomial(poids, n_par_epoque, replacement=True, generator=g)
        bs, somme, i = CONFIG["batch"], 0.0, 0
        while i < n_par_epoque:
            j = idx[i:min(i + bs, n_par_epoque)]
            i += len(j)
            if ep == 1 and i == 200 * bs and n_par_epoque > PLAFOND:
                prevu = (time.time() - t0) / i * n_par_epoque
                if prevu > LIMITE_EPOQUE_S:
                    n_par_epoque = PLAFOND
                    CONFIG["fenetres_par_epoque_max"] = PLAFOND
                    journal(f"- Durée prévue d'une époque complète : {prevu / 60:.0f} min, plus que 15 min. "
                            f"Je plafonne à {PLAFOND} fenêtres tirées par époque.")
            opt.zero_grad()
            loss = nn.functional.cross_entropy(model(Xt[j]), yt[j])
            loss.backward()
            opt.step()
            somme += float(loss) * len(j)
            if (i // bs) % 200 == 0:
                print(f"    époque {ep} lot {i // bs}/{n_par_epoque // bs} perte {float(loss):.4f} "
                      f"({time.time() - t0:.0f} s)", flush=True)
        pv = perte_ponderee(model, Xvu, yvu, cntv)
        duree = time.time() - t0
        journal(f"- Époque {ep} : perte train {somme / n_par_epoque:.4f}, perte val normal {pv:.4f}, "
                f"{n_par_epoque} fenêtres tirées, {duree / 60:.1f} min.")
        if pv < meilleure - 1e-4:
            meilleure, attente = pv, 0
            etat = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            attente += 1
            if attente >= CONFIG["patience"]:
                journal(f"- Arrêt anticipé après l'époque {ep} (pas de progrès depuis {attente} époques).")
                break
    model.load_state_dict(etat)
    return model, (time.time() - t_debut) / 60, meilleure, ep


def surprises_par_bloc(model, B, masque, k_liste):
    W = CONFIG["fenetre"]
    Xw, y, owners, positions = fenetres(B, masque, W)
    Xu, yu, _, inv = regrouper(Xw, y)
    r = rangs(model, Xu, yu)[inv]
    blocs = np.flatnonzero(masque)
    loc = np.searchsorted(blocs, owners)
    res = {}
    for k in k_liste:
        s = r >= k
        nb = np.bincount(loc, weights=s, minlength=len(blocs))
        # position de la première surprise (n+1 si aucune)
        pos = np.where(s, positions, 10**9)
        prem = np.full(len(blocs), 10**9)
        np.minimum.at(prem, loc, pos)
        res[k] = {"nombre": nb, "part": nb / (B["n"][blocs] + 1), "premiere": prem}
    return blocs, res


def temps_de(B, blocs, position):
    """Temps écoulé depuis la première ligne du bloc pour une position (la fin = dernière ligne)."""
    pos = np.minimum(position, B["n"][blocs] - 1)
    return B["t"][B["debut"][blocs] + pos]


def main():
    journal(f"\n## {heure()} Étape 3 : DeepLog corrigé")
    journal(f"- Configuration : {json.dumps({k: v for k, v in CONFIG.items()}, ensure_ascii=False)}")
    B = charger_blocs()
    meta = B["meta"]
    label, split = meta["label"].values, meta["split"].values
    model, t_train, perte_val, n_ep = entrainer(B, meta)

    # Choix de top_k et du score de bloc sur val
    blocs_v, res_v = surprises_par_bloc(model, B, split == "val", CONFIG["top_k_essayes"])
    yv = label[blocs_v]
    essais = []
    for k in CONFIG["top_k_essayes"]:
        for nom in CONFIG["scores_essayes"]:
            sc = res_v[k][nom]
            sv = seuil(sc[yv == 0])
            pred = sc > sv
            m = mesures(yv, pred)
            essais.append({"k": k, "score": nom, "seuil": sv, **m})
            ajouter_ligne(HISTO, {"date": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "fenetre": CONFIG["fenetre"],
                                  "cachee": CONFIG["cachee"], "couches": CONFIG["couches"], "epoques": n_ep,
                                  "perte_val_normal": round(perte_val, 4), "top_k": k, "score_bloc": nom,
                                  "seuil": sv, **{c + "_val": v for c, v in m.items()},
                                  "temps_entrainement_min": round(t_train, 1)})
            journal(f"- top_k {k}, score {nom} : seuil {sv:.4g}, F1 val {m['f1']} "
                    f"(précision {m['precision']}, rappel {m['rappel']}).")
    best = max(essais, key=lambda e: e["f1"])
    k, nom, sv = best["k"], best["score"], best["seuil"]
    journal(f"- Réglage choisi sur val : top_k {k}, score {nom}, seuil {sv:.4g}, F1 val {best['f1']}.")

    MODELES.mkdir(exist_ok=True)
    torch.save(model.state_dict(), MODELES / "deeplog.pt")
    conf = {**CONFIG, "top_k": k, "score_bloc": nom, "seuil": sv, "f1_val": best["f1"], "epoques_faites": n_ep,
            "perte_val_normal": perte_val, "temps_entrainement_min": t_train, "graine": GRAINE,
            "numeros": "0 remplissage, 1-30 E1-E30, 31 fin", "date": dt.datetime.now().isoformat()}
    (MODELES / "deeplog.json").write_text(json.dumps(conf, indent=2, ensure_ascii=False), encoding="utf-8")

    # Test, une seule fois
    t0 = time.time()
    blocs_t, res_t = surprises_par_bloc(model, B, split == "test", [k])
    tpred = time.time() - t0
    sc = res_t[k][nom]
    pred = sc > sv
    chemin = RESULTATS / "deeplog_test.csv"
    pd.DataFrame({"block_id": meta["block_id"].values[blocs_t], "score": sc, "pred": pred.astype(int)}) \
        .to_csv(chemin, index=False)
    yt = label[blocs_t]
    m = mesures(yt, pred)
    prem = res_t[k]["premiere"]
    t_prem = np.where(prem < 10**9, temps_de(B, blocs_t, np.minimum(prem, 10**6)), np.nan)
    pd.DataFrame({"block_id": meta["block_id"].values[blocs_t], "pred": pred.astype(int),
                  "t_premiere_surprise_s": t_prem}).to_csv(RESULTATS / "deeplog_test_delais.csv", index=False)
    d = t_prem[(yt == 1) & pred]
    sortie = subprocess.run([sys.executable, str(HDFS_V1 / "evaluate.py"), "--pred", str(chemin),
                             "--model", "DeepLog corrige", "--member", "Temps reel",
                             "--summary", str(RESULTATS / "summary_temps_reel.csv"),
                             "--train-time", str(round(t_train, 2)), "--pred-time", str(round(tpred, 2)),
                             "--machine", "i7-7600U 4 coeurs, 16 Go, CPU"],
                            capture_output=True, text=True, encoding="utf-8")
    print(sortie.stdout, sortie.stderr)
    journal(f"- Test (une seule fois) : précision {m['precision']}, rappel {m['rappel']}, F1 {m['f1']} "
            f"(VP {m['VP']}, FP {m['FP']}, FN {m['FN']}). Délai entre la première ligne et la première surprise, "
            f"anomalies détectées : médiane {np.nanmedian(d):.0f} s, q90 {np.nanquantile(d, 0.9):.0f} s. "
            f"evaluate.py : {'ligne ajoutée' if sortie.returncode == 0 else 'ERREUR ' + sortie.stderr.strip()}.")


if __name__ == "__main__":
    main()
