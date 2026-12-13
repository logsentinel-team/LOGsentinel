"""Dictionnaire de phrases : une phrase lisible par caractéristique."""

# À compléter au fil de l'eau avec les vraies caractéristiques (DT205).
# Format : nom -> (phrase si valeur haute, phrase si valeur basse)
PHRASES: dict[str, tuple[str, str]] = {
    "duree_totale": ("la durée totale de l'opération est anormalement longue",
                     "la durée totale de l'opération est anormalement courte"),
    "nb_spans": ("le nombre de spans est anormalement élevé",
                 "le nombre de spans est anormalement faible"),
    "nb_erreurs": ("le nombre de spans en erreur est élevé",
                   "il y a peu d'erreurs comparé à ce type de panne"),
}


def phrase_pour(caracteristique: str, haute: bool) -> str:
    """Phrase lisible ; repli automatique si la caractéristique n'est pas listée."""
    if caracteristique in PHRASES:
        return PHRASES[caracteristique][0 if haute else 1]
    nom = caracteristique.replace("_", " ")
    return f"la caractéristique « {nom} » est {'élevée' if haute else 'basse'}"


def caracteristiques_sans_phrase(noms: list[str]) -> list[str]:
    """Pour savoir ce qu'il reste à rédiger."""
    return [n for n in noms if n not in PHRASES]