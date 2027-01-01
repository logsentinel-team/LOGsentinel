import time
from datetime import datetime

from commun.schemas import Detection
from coeur.coordinateur import Coordinateur
from tests.stockage import StockageMemoire


from coeur.diagnostiqueur_client import FauxDiagnostiqueur
from commun.schemas import Span


from commun import statuts

def det(i, couleur="orange", bloc="blk_1", score=0.5, trace_id=None):
    return Detection(detection_id=f"d-{i}", block_id=bloc, couche=1,
                     couleur=couleur, score=score, trace_id=trace_id,
                     horodatage=datetime.now())


# ---------------- ALE01 ----------------
def test_premiere_detection_cree_alerte():
    c = Coordinateur(StockageMemoire())
    a = c.traiter_detection(det(1))
    assert a.alert_id == "a-blk_1" and len(a.historique) == 1


def test_seconde_detection_met_a_jour():
    c = Coordinateur(StockageMemoire())
    c.traiter_detection(det(1, "orange", score=0.4))
    a = c.traiter_detection(det(2, "rouge", score=0.9))
    assert len(a.historique) == 2
    assert a.couleur == "rouge" and a.dernier_score == 0.9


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
    debut = time.perf_counter()
    a = c.traiter_detection(d)
    c.lancer_enrichissement(a)
    assert time.perf_counter() - debut < 0.1   # rend la main tout de suite
    c.lancer_enrichissement(a)                 # 2e appel : pas de 2e tâche
    assert len(c._taches) == 1
    for t in c._taches.values():
        t.cancel()



# ---------------- ALE03 ----------------
class SourceComplete:
    async def chercher(self, trace_id):
        return [Span(trace_id=trace_id, span_id="s1", fin=datetime.now(),
                     recu_a=datetime.now())]


def monter(diag, source=None):
    c = Coordinateur(StockageMemoire(), source_spans=source or SourceComplete(),
                     diagnostiqueur=diag, essais=2, delai_s=0)
    a = c.traiter_detection(det(1, "rouge", bloc="blk_7", score=0.9, trace_id="t7"))
    return c, a


async def test_diagnostic_ecrit_dans_alerte():
    diag = FauxDiagnostiqueur()
    c, a = monter(diag)
    c.lancer_enrichissement(a)
    await c._taches[a.alert_id]
    r = c.stockage.lire(a.alert_id)
    assert r.statut == "diagnostiquee"
    assert r.diagnostic.type == "panne_datanode"
    assert r.diagnostic.confiance == 0.92
    assert r.diagnostic.deuxieme_choix == "panne_reseau"


async def test_texte_final_est_persiste_apres_diagnostic():
    diag = FauxDiagnostiqueur(resultat={
        "type": "Proc_killDN",
        "confiance": 0.92,
        "deuxieme_choix": "Sys_deadDN",
    })
    c, a = monter(diag)
    assert a.explication == "explication en attente"

    c.lancer_enrichissement(a)
    await c._taches[a.alert_id]

    r = c.stockage.lire(a.alert_id)
    assert "Panne diagnostiquée : Proc_killDN" in r.explication
    assert "Fiche Proc_killDN" in r.explication
    assert "Pourquoi le bloc a été signalé" in r.explication


async def test_erreur_modele():
    c, a = monter(FauxDiagnostiqueur(erreur=RuntimeError("boom")))
    c.lancer_enrichissement(a)
    await c._taches[a.alert_id]
    r = c.stockage.lire(a.alert_id)
    assert r.statut == "erreur_modele" and r.diagnostic is None
    assert r.couleur == "rouge"          # l'alerte reste exploitable


async def test_pas_de_diagnostic_si_trace_introuvable():
    diag = FauxDiagnostiqueur()
    c, a = monter(diag, source=SourceVide())
    c.lancer_enrichissement(a)
    await c._taches[a.alert_id]
    assert diag.appels == 0
    assert c.stockage.lire(a.alert_id).statut == "trace_introuvable"


async def test_une_seule_recherche_et_un_seul_diagnostic():
    diag = FauxDiagnostiqueur()
    c, a = monter(diag)
    c.lancer_enrichissement(a)
    c.lancer_enrichissement(a)
    await c._taches[a.alert_id]
    assert diag.appels == 1



# ---------------- ALE04 ----------------
class SourceIncomplete:
    async def chercher(self, trace_id):
        return [Span(trace_id=trace_id, span_id="s1", recu_a=datetime.now())]


async def lancer(c, a):
    c.lancer_enrichissement(a)
    await c._taches[a.alert_id]
    return c.stockage.lire(a.alert_id)


async def test_sans_trace():
    c = Coordinateur(StockageMemoire(), source_spans=SourceVide(),
                     diagnostiqueur=FauxDiagnostiqueur(), essais=2, delai_s=0)
    a = c.traiter_detection(det(1, "rouge", bloc="blk_s", trace_id=None))
    r = await lancer(c, a)
    assert r.statut == statuts.SANS_TRACE and r.diagnostic is None


async def test_trace_incomplete_pas_de_diagnostic():
    diag = FauxDiagnostiqueur()
    c, a = monter(diag, source=SourceIncomplete())
    r = await lancer(c, a)
    assert r.statut == statuts.TRACE_INCOMPLETE
    assert diag.appels == 0


async def test_incertain_sous_le_seuil():
    diag = FauxDiagnostiqueur(resultat={"type": "panne_datanode", "confiance": 0.3,
                                        "deuxieme_choix": "panne_reseau"})
    c, a = monter(diag)
    r = await lancer(c, a)
    assert r.statut == statuts.INCERTAIN
    assert r.diagnostic.confiance == 0.3      # le diagnostic reste écrit


async def test_confiance_egale_au_seuil_est_fiable():
    diag = FauxDiagnostiqueur(resultat={"type": "x", "confiance": 0.5,
                                        "deuxieme_choix": None})
    c, a = monter(diag)
    r = await lancer(c, a)
    assert r.statut == statuts.DIAGNOSTIQUEE