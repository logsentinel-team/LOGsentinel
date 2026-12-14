# Étape 6 : figer XGBoost v3, avec les réglages et la préparation d'Assia
# (members/assia/xgboost.ipynb) : colonnes colonnes_caract(), poids_classes() sur train,
# max_depth 5, learning_rate 0.3, 1000 arbres au plus, arrêt anticipé 30 sur la log-loss de val.
# Lancer depuis la racine du dépôt : python hdfs_v3/modele_final/figer_xgboost.py
import sys
import time
import subprocess
import datetime as dt
from pathlib import Path

import numpy as np
import joblib
import shap
from xgboost import XGBClassifier
from sklearn.metrics import f1_score

ICI = Path(__file__).resolve().parent
V3 = ICI.parent
sys.path.insert(0, str(V3))
from donnees import charger_traces, parties, colonnes_caract, noms_pannes, poids_classes, ecrire_predictions  # noqa: E402

JOURNAL = V3.parent / "hdfs_v1" / "temps_reel" / "journal.md"


def heure():
    return dt.datetime.now().strftime("%H:%M")


def journal(texte):
    with open(JOURNAL, "a", encoding="utf-8") as f:
        f.write(texte.rstrip() + "\n")
    print(texte, flush=True)


SEED = 42
np.random.seed(SEED)
NOMS = noms_pannes()
C = colonnes_caract()
p = parties(charger_traces())
X_train, y_train = p["train"][C], p["train"]["label"].values
X_val, y_val = p["val"][C], p["val"]["label"].values
X_test, y_test = p["test"][C], p["test"]["label"].values
w_train = np.asarray(poids_classes(y_train))[y_train]

model = XGBClassifier(n_estimators=1000, max_depth=5, learning_rate=0.3, objective="multi:softprob",
                      eval_metric="mlogloss", early_stopping_rounds=30, tree_method="hist",
                      n_jobs=-1, random_state=SEED)
t0 = time.time()
model.fit(X_train, y_train, sample_weight=w_train,
          eval_set=[(X_train, y_train), (X_val, y_val)], verbose=False)
temps_train = (time.time() - t0) / 60
f1_val = f1_score(y_val, model.predict(X_val), average="macro")

t0 = time.time()
proba = model.predict_proba(X_test)
pred = proba.argmax(axis=1)
temps_pred = time.time() - t0
f1_test = f1_score(y_test, pred, average="macro")
chemin = ICI / "xgboost_v3_test.csv"
ecrire_predictions(p["test"], pred, chemin, proba=proba)
sortie = subprocess.run([sys.executable, str(V3 / "evaluate.py"), "--pred", str(chemin), "--model", "XGBoost fige",
                         "--member", "Modele final", "--summary", str(ICI / "summary_modele_final.csv"),
                         "--train-time", str(round(temps_train, 3)), "--pred-time", str(round(temps_pred, 3)),
                         "--machine", "i7-7600U 4 coeurs, 16 Go, CPU"],
                        capture_output=True, text=True, encoding="utf-8")
print(sortie.stdout, sortie.stderr)

joblib.dump({"modele": model, "colonnes": list(C), "pannes": list(NOMS), "date": dt.datetime.now().isoformat(),
             "f1_macro_val": float(f1_val), "f1_macro_test": float(f1_test),
             "reglages": {"max_depth": 5, "learning_rate": 0.3, "arbres": int(model.best_iteration + 1),
                          "poids_classes": "poids_classes(y_train)", "graine": SEED}},
            ICI / "xgboost_v3.joblib")

# Vérification SHAP sur une trace de test
exp = shap.TreeExplainer(model)
i = 0
x = X_test.iloc[[i]]
classe = int(pred[i])
sv = exp.shap_values(x)
sv = np.asarray(sv)
# forme selon la version de shap : (1, n_col, n_classes) ou (n_classes, 1, n_col)
contrib = sv[0, :, classe] if sv.shape[-1] == len(NOMS) else sv[classe, 0, :]
ordre = np.argsort(-np.abs(contrib))[:3]
lignes = "\n".join(f"| {C[j]} | {x.iloc[0, j]:g} | {contrib[j]:+.4f} |" for j in ordre)
(ICI / "verification_shap.md").write_text(f"""# Vérification de SHAP sur XGBoost v3 figé

Modèle : `hdfs_v3/modele_final/xgboost_v3.joblib`. Explication : `shap.TreeExplainer` (shap {shap.__version__}).

Trace de test examinée : `{p['test']['trace_id'].values[i]}` (première trace de test).
Vraie panne : {NOMS[int(y_test[i])]}. Panne prédite : {NOMS[classe]} (probabilité {proba[i, classe]:.3f}).

Les 3 plus fortes contributions à la classe prédite (valeurs SHAP, en log-odds) :

| colonne | valeur dans la trace | contribution |
|---|---|---|
{lignes}

Forme du tableau renvoyé par shap_values : {tuple(sv.shape)}. TreeExplainer fonctionne sur ce modèle.
""", encoding="utf-8")

journal(f"""
## {heure()} Étape 6 : XGBoost v3 figé
- Réglages d'Assia repris : max_depth 5, learning_rate 0.3, arrêt anticipé 30 (log-loss val), poids des classes, {len(C)} colonnes de colonnes_caract(). Arbres gardés : {model.best_iteration + 1} (Assia : 112).
- F1 macro val {f1_val:.4f} (Assia : 0,8717), test {f1_test:.4f} (référence 0,847). evaluate.py : {'ligne ajoutée dans hdfs_v3/modele_final/summary_modele_final.csv' if sortie.returncode == 0 else 'ERREUR ' + sortie.stderr.strip()}.
- Sauvé : hdfs_v3/modele_final/xgboost_v3.joblib (modèle, colonnes, pannes, date, F1 val et test).
- SHAP : TreeExplainer fonctionne, exemple dans hdfs_v3/modele_final/verification_shap.md.
""")
