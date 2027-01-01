import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional, Protocol

from commun.config import CONFIG
from commun.schemas import Span

log = logging.getLogger(__name__)

# Valeurs par défaut lues dans le config partagé (converties en nombres)
ESSAIS_DEFAUT = int(CONFIG["TRACE_ESSAIS"])
PAUSE_DEFAUT_S = float(CONFIG["TRACE_PAUSE_S"])
SILENCE_DEFAUT_S = float(CONFIG["TRACE_SILENCE_S"])

# Statuts renvoyés (utilisés par ALE04)
COMPLETE = "complete"
INCOMPLETE = "trace_incomplete"
INTROUVABLE = "trace_introuvable"
SANS_TRACE = "sans_trace"


class SourceSpans(Protocol):
    """OpenSearch en production, fausse source en test."""
    async def chercher(self, trace_id: str) -> list[Span]: ...


def trace_complete(spans: list[Span], maintenant: Optional[datetime] = None,
                   silence_s: float = SILENCE_DEFAUT_S) -> bool:
    """Règle DT207 : span racine terminé, OU silence de silence_s secondes."""
    if not spans:
        return False
    racine = [s for s in spans if s.parent_id is None]
    if any(s.fin is not None for s in racine):
        return True
    maintenant = maintenant or datetime.now(timezone.utc)
    dernier = max((s.ingere_le for s in spans if s.ingere_le), default=None)
    return dernier is not None and (maintenant - dernier).total_seconds() >= silence_s


async def chercher_trace(
    trace_id: Optional[str],
    source: SourceSpans,
    essais: int = ESSAIS_DEFAUT,
    delai_s: float = PAUSE_DEFAUT_S,
) -> tuple[str, list[Span]]:
    """Cherche la trace avec N essais. Renvoie (statut, spans).

    asyncio.sleep rend la main : les autres détections continuent
    pendant l'attente.
    """
    if not trace_id:
        return SANS_TRACE, []

    spans: list[Span] = []
    for essai in range(1, essais + 1):
        try:
            spans = await source.chercher(trace_id)
        except Exception:
            log.exception("Erreur de lecture des spans (essai %d)", essai)
            spans = []

        if spans and trace_complete(spans):
            log.info("Trace %s complète (essai %d)", trace_id, essai)
            return COMPLETE, spans

        if essai < essais:
            await asyncio.sleep(delai_s)

    statut = INCOMPLETE if spans else INTROUVABLE
    log.warning("Trace %s : %s après %d essais", trace_id, statut, essais)
    return statut, spans
