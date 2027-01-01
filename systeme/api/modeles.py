"""Fiche des modèles figés (écran Modèles) : lue dans les fichiers de résultats du dépôt, jamais recopiée à la main."""
import csv
from datetime import datetime, timezone

from systeme.commun.config import RACINE, chemin

RESULTATS_V1 = RACINE / "hdfs_v1" / "temps_reel" / "resultats"
RESULTATS_V3 = RACINE / "hdfs_v3" / "modele_final"
FICHIERS_MODELES = ["regles_couche1.json", "deeplog.json", "deeplog.pt", "ocsvm_sessions.joblib",
                    "xgboost_v3.joblib", "references_explication.json", "fiches.json"]


def _lignes(fichier):
    if not fichier.exists():
        return []
    with open(fichier, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _nombre(texte):
    try:
        return float(texte)
    except (TypeError, ValueError):
        return None


def fichiers_modeles():
    dossier = chemin("DOSSIER_MODELES")
    resultat = []
    for nom in FICHIERS_MODELES:
        f = dossier / nom
        resultat.append({
            "fichier": nom,
            "present": f.exists(),
            "modifie_le": datetime.fromtimestamp(f.stat().st_mtime, timezone.utc).isoformat() if f.exists() else None,
        })
    return resultat


def fiche_modeles():
    v1 = {l["model"]: l for l in _lignes(RESULTATS_V1 / "summary_temps_reel.csv")}
    v3 = _lignes(RESULTATS_V3 / "summary_modele_final.csv")
    ensemble = {l["couches"]: l for l in _lignes(RESULTATS_V1 / "couches_ensemble.csv")}

    def v1_de(nom_modele, nom_couches):
        l, e = v1.get(nom_modele, {}), ensemble.get(nom_couches, {})
        return {"precision": _nombre(l.get("precision")), "rappel": _nombre(l.get("recall")),
                "f1": _nombre(l.get("f1")), "delai_median_s": _nombre(e.get("delai_median_s"))}

    modeles = [
        {"nom": "Règles", "role": "Couche 1, à chaque ligne", "couleur": "rouge",
         "detail": "Événement jamais vu dans un bloc normal, ou compte au-dessus du maximum normal.",
         "test": v1_de("Regles couche 1", "règles")},
        {"nom": "DeepLog", "role": "Couche 1, indice orange", "couleur": "orange",
         "detail": "Fenêtre de 10 événements ; l'événement suivant doit être parmi les 5 plus probables.",
         "test": v1_de("DeepLog corrige", "DeepLog")},
        {"nom": "One-Class SVM", "role": "Couche 2, par session de 60 s", "couleur": "rouge",
         "detail": "Compteurs cumulés du bloc notés à la fin de chaque session.",
         "test": v1_de("OCSVM sessions X=60", "OCSVM sessions")},
    ]
    if v3:
        l = v3[0]
        par_type = {k[3:]: _nombre(v) for k, v in l.items() if k.startswith("f1_") and k != "f1_macro"
                    and k != "f1_pire_type"}
        modeles.append({"nom": "XGBoost v3", "role": "Diagnostic, 11 types de panne", "couleur": "violet",
                        "detail": "Calculé sur les 90 caractéristiques de la trace, expliqué avec SHAP.",
                        "test": {"precision": _nombre(l.get("precision_macro")), "rappel": _nombre(l.get("recall_macro")),
                                 "f1": _nombre(l.get("f1_macro")), "pire_type": l.get("pire_type"),
                                 "f1_pire_type": _nombre(l.get("f1_pire_type")), "f1_par_type": par_type}})

    choix_x = [{"x": l["X"], "f1_val": _nombre(l["f1_val"]), "fausses_alertes": int(l["FP_val"]),
                "manques": int(l["FN_val"]), "sessions_par_bloc": _nombre(l["sessions_par_bloc_val"])}
               for l in _lignes(RESULTATS_V1 / "historique_ocsvm.csv")]
    return {"modeles": modeles, "choix_x": choix_x, "x_retenu": "60", "fichiers": fichiers_modeles()}
