from datetime import datetime, timezone

from commun import statuts
from commun.schemas import Alerte, Diagnostic, EntreeHistorique
from coeur.textes import actualiser_explication, charger_fiches


def alerte(diagnostic=None, historique=None):
    return Alerte(
        alerte_id="blk_1", block_id="blk_1", cree_le=datetime.now(timezone.utc),
        mis_a_jour_le=datetime.now(timezone.utc), couleur="rouge",
        diagnostic=diagnostic or Diagnostic(), historique=historique or [],
    )


def entree(source="regle_jamais_vu", resume="E7 jamais vu en normal"):
    return EntreeHistorique(detection_id="d-1", source=source, couleur="rouge",
                            horodatage=datetime.now(timezone.utc), resume=resume)


def test_explication_reste_en_attente_pendant_le_traitement():
    a = alerte()
    result = actualiser_explication(a, fiches={})
    assert result.etat == "en_attente"


def test_mode_degrade_assemble_objet_et_raisons():
    a = alerte(Diagnostic(statut=statuts.TRACE_INTROUVABLE), [entree()])
    result = actualiser_explication(a, fiches={})
    assert result.etat == "prete"
    assert "Trace introuvable" in result.texte
    assert result.raisons_detection[0]["evenement"] == "E7"


def test_diagnostic_inclut_fiche_et_format_objet():
    a = alerte(Diagnostic(statut=statuts.OK, type="Proc_killDN", confiance=0.85))
    result = actualiser_explication(a, [
        {"type": "jamais_vu", "evenement": "E7", "valeur": 1, "habituel": 0}],
        {"Proc_killDN": {"sens": "Le processus DataNode a été arrêté.",
                         "verifier": "Vérifier le service DataNode."}})
    assert result.etat == "prete" and "85%" in result.texte
    assert result.fiche["sens"] == "Le processus DataNode a été arrêté."
    assert result.fiche["verifier"] == "Vérifier le service DataNode."


def test_fiches_fournissent_les_11_types_de_panne():
    fiches = charger_fiches()
    assert len(fiches) == 11
