from datetime import datetime, timezone

from commun.schemas import Detection
from coeur.coordinateur import Coordinateur
from tests.stockage import StockageMemoire


from coeur.diagnostiqueur_client import FauxDiagnostiqueur
from commun.schemas import Span


from commun import statuts

def det(i, couleur="orange", bloc="blk_1", score=0.5, trace_id=None):
    return Detection(detection_id=f"d-{i}", block_id=bloc, source="deeplog",
                     session_numero=1, couleur=couleur, score=score,
                     horodatage=datetime.now(timezone.utc))


# ---------------- ALE01 ----------------
def test_premiere_detection_cree_alerte():
    c = Coordinateur(StockageMemoire())
    a = c.traiter_detection(det(1))
    assert a.alerte_id == "blk_1" and a.statut == "ouverte" and len(a.historique) == 1


def test_seconde_detection_met_a_jour():
    c = Coordinateur(StockageMemoire())
    c.traiter_detection(det(1, "orange", score=0.4))
    a = c.traiter_detection(det(2, "rouge", score=0.9))
    assert len(a.historique) == 2
    assert a.couleur == "rouge" and a.derniere_detection["score"] == 0.9
    assert a.nb_detections == 2


def test_rouge_ne_redevient_pas_orange():
    c = Coordinateur(StockageMemoire())
    c.traiter_detection(det(1, "rouge"))
    a = c.traiter_detection(det(2, "orange"))
    assert a.couleur == "rouge"


def test_idempotence():
    c = Coordinateur(StockageMemoire())
    for _ in range(3):
        a = c.traiter_detection(det(1))
    assert len(a.historique) == 1


# ---------------- ALE02 ----------------
class SourceVide:
    async def chercher(self, trace_id):
        return []


async def test_attente_ne_bloque_pas():
    c = Coordinateur(StockageMemoire(), source_spans=SourceVide(), essais=2, delai_s=0.1)
    d = det(1, "rouge", bloc="blk_9", score=0.9, trace_id="t9")
    a = c.traiter_detection(d)
    c.lancer_enrichissement(a)
    assert not c._taches[a.alerte_id].done()  # la recherche réseau reste en arrière-plan
    c.lancer_enrichissement(a)                 # 2e appel : pas de 2e tâche
    assert len(c._taches) == 1
    for t in c._taches.values():
        t.cancel()



# ---------------- ALE03 ----------------
class SourceComplete:
    async def chercher(self, trace_id):
        return [Span(trace_id=trace_id, span_id="s1", operation="test", role="namenode",
                     agent="Namenode", machine="namenode", debut=datetime.now(timezone.utc),
                     fin=datetime.now(timezone.utc),
                     ingere_le=datetime.now(timezone.utc))]


class SourceLogs:
    def trace_id_pour_bloc(self, block_id):
        return "t7"


def monter(diag, source=None):
    c = Coordinateur(StockageMemoire(), source_spans=source or SourceComplete(),
                     diagnostiqueur=diag, essais=2, delai_s=0, source_logs=SourceLogs())
    a = c.traiter_detection(det(1, "rouge", bloc="blk_7", score=0.9, trace_id="t7"))
    return c, a


async def test_diagnostic_ecrit_dans_alerte():
    diag = FauxDiagnostiqueur()
    c, a = monter(diag)
    c.lancer_enrichissement(a)
    await c._taches[a.alerte_id]
    r = c.stockage.lire(a.alerte_id)
    assert r.statut == "ouverte" and r.diagnostic.statut == "ok"
    assert r.diagnostic.type == "panne_datanode"
    assert r.diagnostic.confiance == 0.92
    assert r.diagnostic.second_type == "panne_reseau"


async def test_texte_final_est_persiste_apres_diagnostic():
    diag = FauxDiagnostiqueur(resultat={
        "type": "Proc_killDN",
        "confiance": 0.92,
        "second_type": "Sys_deadDN",
        "second_confiance": 0.07,
    })
    c, a = monter(diag)
    assert a.explication.etat == "en_attente"

    c.lancer_enrichissement(a)
    await c._taches[a.alerte_id]

    r = c.stockage.lire(a.alerte_id)
    assert r.explication.etat == "prete"
    assert "Proc_killDN" in r.explication.texte
    assert r.explication.fiche["sens"]


async def test_erreur_modele():
    c, a = monter(FauxDiagnostiqueur(erreur=RuntimeError("boom")))
    c.lancer_enrichissement(a)
    await c._taches[a.alerte_id]
    r = c.stockage.lire(a.alerte_id)
    assert r.diagnostic.statut == "erreur_modele"
    assert r.couleur == "rouge"          # l'alerte reste exploitable


async def test_pas_de_diagnostic_si_trace_introuvable():
    diag = FauxDiagnostiqueur()
    c, a = monter(diag, source=SourceVide())
    c.lancer_enrichissement(a)
    await c._taches[a.alerte_id]
    assert diag.appels == 0
    assert c.stockage.lire(a.alerte_id).diagnostic.statut == statuts.TRACE_INTROUVABLE


async def test_une_seule_recherche_et_un_seul_diagnostic():
    diag = FauxDiagnostiqueur()
    c, a = monter(diag)
    c.lancer_enrichissement(a)
    c.lancer_enrichissement(a)
    await c._taches[a.alerte_id]
    assert diag.appels == 1



# ---------------- ALE04 ----------------
class SourceIncomplete:
    async def chercher(self, trace_id):
        return [Span(trace_id=trace_id, span_id="s1", operation="test", role="namenode",
                     agent="Namenode", machine="namenode", debut=datetime.now(timezone.utc),
                     ingere_le=datetime.now(timezone.utc))]


async def lancer(c, a):
    c.lancer_enrichissement(a)
    await c._taches[a.alerte_id]
    return c.stockage.lire(a.alerte_id)


async def test_sans_trace():
    c = Coordinateur(StockageMemoire(), source_spans=SourceVide(),
                     diagnostiqueur=FauxDiagnostiqueur(), essais=2, delai_s=0)
    a = c.traiter_detection(det(1, "rouge", bloc="blk_s", trace_id=None))
    r = await lancer(c, a)
    assert r.statut == "ouverte" and r.diagnostic.statut == statuts.SANS_TRACE


async def test_trace_incomplete_pas_de_diagnostic():
    diag = FauxDiagnostiqueur()
    c, a = monter(diag, source=SourceIncomplete())
    r = await lancer(c, a)
    assert r.diagnostic.statut == statuts.TRACE_INCOMPLETE
    assert diag.appels == 0


async def test_incertain_sous_le_seuil():
    diag = FauxDiagnostiqueur(resultat={"type": "panne_datanode", "confiance": 0.3,
                                        "second_type": "panne_reseau", "second_confiance": 0.4})
    c, a = monter(diag)
    r = await lancer(c, a)
    assert r.diagnostic.statut == statuts.INCERTAIN
    assert r.diagnostic.confiance == 0.3      # le diagnostic reste écrit


async def test_confiance_egale_au_seuil_est_fiable():
    diag = FauxDiagnostiqueur(resultat={"type": "x", "confiance": 0.5,
                                        "second_type": None, "second_confiance": None})
    c, a = monter(diag)
    r = await lancer(c, a)
    assert r.diagnostic.statut == statuts.OK
