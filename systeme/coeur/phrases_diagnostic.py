"""Dictionnaire de phrases : une description lisible par caractéristique.

Les 90 caractéristiques de xgboost_v3 sont couvertes : une liste explicite
pour les agrégats, et deux motifs pour les familles op_* et err_NN.
"""

DESCRIPTIONS: dict[str, str] = {
    "n_etapes": "le nombre d'étapes (spans) de la trace",
    "n_machines": "le nombre de machines traversées",
    "n_datanodes": "le nombre de DataNodes impliqués",
    "n_echecs": "le nombre d'étapes en échec",
    "n_types_erreur": "le nombre de types d'erreur différents",
    "duree_moy_ms": "la durée moyenne d'une étape (ms)",
    "duree_max_ms": "la durée de l'étape la plus longue (ms)",
    "duree_totale_ms": "la durée cumulée des étapes (ms)",
    "pos_premier_echec": "la position du premier échec dans la trace",
    "part_echecs": "la part d'étapes en échec",
    "n_aretes_appel": "le nombre d'appels entre composants",
    "echecs_client": "le nombre d'échecs côté client",
    "echecs_namenode": "le nombre d'échecs côté NameNode",
    "echecs_datanode": "le nombre d'échecs côté DataNode",
    "ecriture": "le fait que l'opération soit une écriture",
    "duree_trace_ms": "la durée totale de la trace (ms)",
    "n_fils": "le nombre de fils d'exécution (threads)",
}


def _nom_operation(nom: str) -> str:
    return nom[3:].replace("_", " ")


def description_de(nom: str) -> str:
    """Description lisible d'une caractéristique (jamais d'exception)."""
    if nom in DESCRIPTIONS:
        return DESCRIPTIONS[nom]
    if nom.startswith("op_rpc_"):
        return f"le nombre d'appels RPC « {nom[7:]} »"
    if nom.startswith("op_"):
        return f"le nombre d'appels à l'opération « {_nom_operation(nom)} »"
    if nom.startswith("err_") and nom[4:].isdigit():
        return f"le nombre d'erreurs de type {int(nom[4:])}"
    return f"la caractéristique « {nom.replace('_', ' ')} »"


def _formater(valeur: float) -> str:
    return f"{valeur:.4g}"


def phrase_raison(nom: str, valeur: float, pousse_vers: bool) -> str:
    """Phrase honnête : valeur réelle + sens de l'influence (SHAP)."""
    sens = ("oriente vers ce type de panne" if pousse_vers
            else "va à l'encontre de ce type de panne")
    d = description_de(nom)
    return f"{d[0].upper()}{d[1:]} vaut {_formater(valeur)}, ce qui {sens}."


def phrase_pour(caracteristique: str, haute: bool) -> str:
    """Compatibilité : phrase sans valeur (haute/basse)."""
    return (f"{description_de(caracteristique)} est "
            f"{'élevé' if haute else 'bas'}")


def caracteristiques_sans_phrase(noms: list[str]) -> list[str]:
    """Caractéristiques qui tomberaient sur le repli générique."""
    return [n for n in noms if description_de(n).startswith("la caractéristique «")]