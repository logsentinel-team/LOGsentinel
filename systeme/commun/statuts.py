"""Statuts d'une alerte (lus par l'UI et par l'Explicateur)."""

EN_ATTENTE = "en_attente"            # alerte créée, enrichissement pas fini
DIAGNOSTIQUEE = "diagnostiquee"      # diagnostic fiable
TRACE_TROUVEE = "trace_trouvee"      # trace complète, pas de diagnostiqueur branché

# Modes dégradés (ALE04)
SANS_TRACE = "sans_trace"
TRACE_INTROUVABLE = "trace_introuvable"
TRACE_INCOMPLETE = "trace_incomplete"
ERREUR_MODELE = "erreur_modele"
INCERTAIN = "incertain"

DEGRADES = {SANS_TRACE, TRACE_INTROUVABLE, TRACE_INCOMPLETE, ERREUR_MODELE, INCERTAIN}