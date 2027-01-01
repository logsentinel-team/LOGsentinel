"""Valeurs de statut séparées pour l'alerte et son diagnostic."""

STATUTS_ALERTE = {"ouverte", "vue", "resolue"}
STATUTS_DIAGNOSTIC = {
    "en_attente", "ok", "sans_trace", "trace_introuvable",
    "trace_incomplete", "erreur_modele", "incertain",
}

EN_ATTENTE = "en_attente"
OK = "ok"
SANS_TRACE = "sans_trace"
TRACE_INTROUVABLE = "trace_introuvable"
TRACE_INCOMPLETE = "trace_incomplete"
ERREUR_MODELE = "erreur_modele"
INCERTAIN = "incertain"
