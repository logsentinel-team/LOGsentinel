from datetime import datetime, timedelta, timezone

from coeur.recherche_trace import (
    chercher_trace, trace_complete, COMPLETE, INCOMPLETE, INTROUVABLE, SANS_TRACE,
)
from commun.schemas import Span


def span(i, parent=None, fin=None, recu=None):
    return Span(trace_id="t1", span_id=f"s{i}", parent_id=parent,
                operation="test", role="namenode", agent="Namenode", machine="namenode",
                debut=datetime.now(timezone.utc), fin=fin,
                ingere_le=recu or datetime.now(timezone.utc))


class SourceFixe:
    """Renvoie toujours la même liste, et compte les appels."""
    def __init__(self, spans):
        self.spans, self.appels = spans, 0

    async def chercher(self, trace_id):
        self.appels += 1
        return self.spans


class SourceTardive:
    """Les spans n'apparaissent qu'au 3e essai."""
    def __init__(self, spans):
        self.spans, self.appels = spans, 0

    async def chercher(self, trace_id):
        self.appels += 1
        return self.spans if self.appels >= 3 else []


class SourceCassee:
    async def chercher(self, trace_id):
        raise RuntimeError("OpenSearch hors service")


def test_racine_terminee_est_complete():
    assert trace_complete([span(1, fin=datetime.now(timezone.utc))])


def test_silence_de_10s_est_complete():
    vieux = datetime.now(timezone.utc) - timedelta(seconds=11)
    assert trace_complete([span(1, recu=vieux)], silence_s=10)


def test_recent_sans_fin_est_incomplete():
    assert not trace_complete([span(1)], silence_s=10)


async def test_sans_trace_id():
    statut, spans = await chercher_trace(None, SourceFixe([]), essais=3, delai_s=0)
    assert statut == SANS_TRACE and spans == []


async def test_trace_complete_au_premier_essai():
    src = SourceFixe([span(1, fin=datetime.now(timezone.utc))])
    statut, _ = await chercher_trace("t1", src, essais=3, delai_s=0)
    assert statut == COMPLETE and src.appels == 1


async def test_trace_arrive_au_3e_essai():
    src = SourceTardive([span(1, fin=datetime.now(timezone.utc))])
    statut, _ = await chercher_trace("t1", src, essais=5, delai_s=0)
    assert statut == COMPLETE and src.appels == 3


async def test_introuvable_apres_n_essais():
    src = SourceFixe([])
    statut, _ = await chercher_trace("t1", src, essais=3, delai_s=0)
    assert statut == INTROUVABLE and src.appels == 3


async def test_incomplete_apres_n_essais():
    src = SourceFixe([span(1)])  # pas de fin, reçu à l'instant
    statut, spans = await chercher_trace("t1", src, essais=2, delai_s=0)
    assert statut == INCOMPLETE and len(spans) == 1


async def test_erreur_source_donne_introuvable():
    statut, _ = await chercher_trace("t1", SourceCassee(), essais=2, delai_s=0)
    assert statut == INTROUVABLE
