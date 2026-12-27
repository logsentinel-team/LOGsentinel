"""Tests de DT1-01 sur des objets Ligne, indépendants des modèles et des services."""
import unittest
from concurrent.futures import ThreadPoolExecutor

from systeme.coeur.regroupeur import Regroupeur
from systeme.commun.formats import EVENEMENTS, Ligne


def ligne(evenement="E5", blocs=("blk_1",), date="2026-12-09T10:00:00Z", trace=None):
    return Ligne(date, "datanode-01", "datanode", "hdfs.log", "INFO", "dfs.DataNode",
                 "test", evenement, list(blocs), trace)


class TestRegroupeur(unittest.TestCase):
    def setUp(self):
        self.r = Regroupeur()

    def test_initialisation(self):
        self.assertIsNone(self.r.instantane("blk_1"))
        premiere = ligne()
        etat, = self.r.ajouter_ligne(premiere)
        self.assertEqual(etat.numero_session, 1)
        self.assertEqual(etat.lignes_session, 1)
        self.assertEqual(etat.debut_session, premiere.horodatage)
        self.assertEqual(etat.derniere_vue, premiere.horodatage)
        self.assertEqual(list(etat.compteurs), EVENEMENTS)
        self.assertEqual(etat.compteurs["E5"], 1)
        self.assertEqual(sum(etat.compteurs.values()), 1)
        self.assertEqual(etat.evenements_precedents, ())
        self.assertEqual(etat.derniers_evenements, ["E5"])

    def test_blocs_distincts_et_ligne_sans_bloc(self):
        self.assertEqual(self.r.ajouter_ligne(ligne(blocs=[])), [])
        etats = self.r.ajouter_ligne(ligne(blocs=["blk_-2", "blk_1", "blk_-2"]))
        self.assertEqual([e.block_id for e in etats], ["blk_-2", "blk_1"])
        self.r.ajouter_ligne(ligne("E30", trace="abc"))
        a, b = self.r.instantane("blk_-2"), self.r.instantane("blk_1")
        self.assertEqual(a.lignes_session, 1)
        self.assertEqual(a.trace_ids, [])
        self.assertEqual(a.compteurs["E30"], 0)
        self.assertEqual(b.compteurs["E30"], 1)
        self.assertEqual(b.derniers_evenements, ["E5", "E30"])

    def test_compteurs_cumules_sur_tout_le_vocabulaire(self):
        for compteur in (1, 2):
            for evenement in EVENEMENTS:
                etat, = self.r.ajouter_ligne(ligne(evenement))
                self.assertEqual(etat.compteurs[evenement], compteur)
            self.assertEqual(etat.compteurs, dict.fromkeys(EVENEMENTS, compteur))
            self.assertEqual(etat.lignes_session, 30 * compteur)

    def test_multibloc_contextes_et_traces_distincts(self):
        self.r.ajouter_ligne(ligne("E22", trace="a"))
        self.r.ajouter_ligne(ligne("E9", blocs=["blk_2"]))
        a, b = self.r.ajouter_ligne(ligne("E5", ["blk_1", "blk_2", "blk_1"], trace="b"))
        self.assertEqual(a.evenements_precedents, ("E22",))
        self.assertEqual(b.evenements_precedents, ("E9",))
        self.assertEqual(a.derniers_evenements, ["E22", "E5"])
        self.assertEqual(b.derniers_evenements, ["E9", "E5"])
        self.assertEqual((a.compteurs["E5"], b.compteurs["E5"]), (1, 1))
        # Convention provisoire pour une trace unique sur plusieurs blocs (SIM/DT2).
        self.assertEqual(a.trace_ids, ["a", "b"])
        self.assertEqual(b.trace_ids, ["b"])

    def test_instantanes_independants_dans_les_deux_sens(self):
        ancien, = self.r.ajouter_ligne(ligne(trace="a"))
        self.r.ajouter_ligne(ligne(trace="b"))
        self.assertEqual(ancien.compteurs["E5"], 1)
        self.assertEqual(ancien.derniers_evenements, ["E5"])
        self.assertEqual(ancien.trace_ids, ["a"])
        ancien.compteurs.clear()
        ancien.derniers_evenements.clear()
        ancien.trace_ids.append("c")
        courant = self.r.instantane("blk_1")
        self.assertEqual(courant.compteurs["E5"], 2)
        self.assertEqual(courant.trace_ids, ["a", "b"])
        self.assertEqual(courant.derniers_evenements, ["E5", "E5"])

    def test_silence_et_temps_du_cluster(self):
        for _ in range(3):
            self.r.ajouter_ligne(ligne(trace="a"))
        reprise = "2026-12-09T13:00:00+01:00"
        self.r.ajouter_ligne(ligne(date=reprise, trace="b"))
        etat, = self.r.ajouter_ligne(ligne(date="2026-12-09T11:59:59Z"))
        self.assertEqual(etat.derniere_vue, reprise)
        self.assertEqual(etat.compteurs["E5"], 5)
        self.assertEqual(etat.trace_ids, ["a", "b"])
        # Le regroupeur ne décide pas à lui seul de la clôture DT2.
        self.assertEqual(etat.numero_session, 1)
        self.assertEqual(etat.lignes_session, 5)
        self.assertEqual(etat.debut_session, ligne().horodatage)

    def test_ligne_tardive_conserve_ordre_de_reception(self):
        self.r.ajouter_ligne(ligne("E22", date="2026-12-09T10:00:04Z"))
        etat, = self.r.ajouter_ligne(ligne("E5", date="2026-12-09T10:00:03Z"))
        self.assertEqual(etat.derniere_vue, "2026-12-09T10:00:04Z")
        self.assertEqual(etat.derniers_evenements, ["E22", "E5"])

    def test_inconnu_ne_devient_pas_e30(self):
        self.r.ajouter_ligne(ligne())
        inconnue = ligne(None, date="2026-12-09T10:01:10Z", trace="t")
        etat, = self.r.ajouter_ligne(inconnue)
        self.assertEqual(etat.derniere_vue, inconnue.horodatage)
        self.assertEqual(etat.lignes_session, 2)
        self.assertEqual(etat.evenements_precedents, ("E5",))
        self.assertEqual(etat.trace_ids, ["t"])
        self.assertEqual(sum(etat.compteurs.values()), 1)
        self.assertEqual(etat.derniers_evenements, ["E5"])

    def test_evenement_invalide_aucune_mutation_multibloc(self):
        avant, = self.r.ajouter_ligne(ligne(trace="a"))
        for evenement in ("E31", "E0", "E01", "inconnu", "", 5):
            with self.subTest(evenement=evenement):
                invalide = ligne(evenement, ["blk_1", "blk_2"], "2026-12-09T10:00:01Z", "b")
                with self.assertRaises(ValueError):
                    self.r.ajouter_ligne(invalide)
                self.assertEqual(self.r.instantane("blk_1"), avant)
                self.assertIsNone(self.r.instantane("blk_2"))

    def test_date_ou_bloc_invalide_sans_mutation(self):
        for invalide in (ligne(date="2026-12-09T10:00:00"), ligne(date=""),
                         ligne(blocs=["blk_1", None])):
            with self.subTest(ligne=invalide), self.assertRaises(ValueError):
                self.r.ajouter_ligne(invalide)
            self.assertIsNone(self.r.instantane("blk_1"))

    def test_fenetre_de_dix_par_bloc_avant_et_apres(self):
        for e in EVENEMENTS[:12]:
            self.r.ajouter_ligne(ligne("E30", blocs=["blk_2"]))
            etat, = self.r.ajouter_ligne(ligne(e))
        self.assertEqual(etat.evenements_precedents, tuple(EVENEMENTS[1:11]))
        self.assertEqual(etat.derniers_evenements, EVENEMENTS[2:12])
        self.assertEqual(self.r.instantane("blk_2").derniers_evenements, ["E30"] * 10)

    def test_aucune_mise_a_jour_perdue(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            sorties = pool.map(self.r.ajouter_ligne, [ligne()] * 200)
            compteurs = sorted(etats[0].compteurs["E5"] for etats in sorties)
        self.assertEqual(compteurs, list(range(1, 201)))


class TestAdaptateurRegroupeur(unittest.TestCase):
    def test_lignes_exemples_normalisees_par_inf(self):
        from systeme.adaptateur.analyse import analyser

        noeud, fichier = "datanode-01", "datanode-01/hdfs-datanode.log"
        connue = analyser(
            "261209 143205 143 INFO dfs.DataNode$DataXceiver: Receiving block blk_-12 "
            "src: /10.250.19.102:54106 dest: /10.250.19.102:50010 trace_id=7B14C895409D3157",
            noeud, fichier,
        )
        inconnue = analyser(
            "261209 143206 143 INFO dfs.DataNode: texte libre blk_-12 blk_3 blk_-12 trace_id=-",
            noeud, fichier,
        )
        regroupeur = Regroupeur()
        regroupeur.ajouter_ligne(connue)
        a, b = regroupeur.ajouter_ligne(inconnue)
        self.assertEqual((a.block_id, b.block_id), ("blk_-12", "blk_3"))
        self.assertEqual(a.derniere_vue, "2026-12-09T14:32:06Z")
        self.assertEqual(a.trace_ids, ["7B14C895409D3157"])
        self.assertEqual(a.lignes_session, 2)
        self.assertEqual(a.derniers_evenements, ["E5"])
        self.assertEqual(b.trace_ids, [])
        self.assertEqual(sum(b.compteurs.values()), 0)
        self.assertEqual(b.derniers_evenements, [])
