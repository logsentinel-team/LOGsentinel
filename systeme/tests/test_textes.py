from datetime import datetime

from commun import statuts
from commun.schemas import Alerte, Diagnostic, EntreeHistorique
from coeur.textes import actualiser_explication, charger_fiches


def alerte(statut=statuts.EN_ATTENTE, diagnostic=None, historique=None):
    return Alerte(
        alert_id="a-blk_1",
        block_id="blk_1",
        couleur="rouge",
        statut=statut,
        dernier_score=0.9,
        diagnostic=diagnostic,
        historique=historique or [],
    )


def entree(couche, raison="", evenements=None, score=0.9):
    return EntreeHistorique(
        detection_id=f"d-{couche}",
        couche=couche,
        couleur="rouge",
        score=score,
        horodatage=datetime.now(),
        raison=raison,
        evenements=evenements or [],
    )


def test_explication_reste_en_attente_pendant_le_traitement():
    a = alerte()

    texte = actualiser_explication(a)

    assert texte == "explication en attente"
    assert a.explication == texte


def test_mode_degrade_assemble_statut_et_explication_detection():
    a = alerte(
        statut=statuts.TRACE_INTROUVABLE,
        historique=[
            entree(1, raison="evenement_jamais_vu", evenements=["E7"]),
            entree(2, score=0.12),
        ],
    )

    texte = actualiser_explication(a, fiches={})

    assert "Trace introuvable" in texte
    assert "E7" in texte
    assert "One-Class SVM" in texte
    assert a.explication == texte


def test_diagnostic_inclut_raisons_second_choix_et_fiche():
    a = alerte(
        statut=statuts.DIAGNOSTIQUEE,
        diagnostic=Diagnostic(
            type="Proc_killDN",
            confiance=0.85,
            deuxieme_choix="Sys_deadDN",
            hesitant=True,
            raisons=["Le nombre d'erreurs oriente vers ce type de panne."],
        ),
    )
    fiches = {
        "Proc_killDN": {
            "sens": "Le processus DataNode a été arrêté.",
            "verifier": "Vérifier le service DataNode.",
        }
    }

    texte = actualiser_explication(a, "Couche 1 : E7 jamais vu.", fiches)

    assert "Proc_killDN" in texte and "85%" in texte
    assert "Raisons principales" in texte
    assert "Sys_deadDN" in texte
    assert "Fiche Proc_killDN" in texte
    assert "Vérifier le service DataNode." in texte
    assert "E7 jamais vu" in texte
    assert a.explication == texte


def test_fiches_fournissent_les_11_types_de_panne():
    fiches = charger_fiches()

    assert len(fiches) == 11
    assert fiches["Data_corruptBlk"]["sens"] == "Le contenu d'un bloc de données est corrompu."
