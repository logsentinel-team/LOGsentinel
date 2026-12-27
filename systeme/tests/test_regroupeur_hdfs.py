"""DT1-01 sur les séquences prétraitées de la partition test HDFS_v1.

Depuis la racine, lancer python -m unittest -v systeme.tests.test_regroupeur_hdfs.
DONNEES_V1 peut désigner le dossier des Parquet d'un autre worktree.
Les séquences ne contiennent ni les lignes brutes ni leurs heures individuelles.
Le rejeu utilise donc une date fixe et ne mesure aucune latence de détection.
"""
import unittest

import pandas as pd

from systeme.coeur.regroupeur import Regroupeur
from systeme.commun.config import chemin
from systeme.commun.formats import EVENEMENTS, Ligne


class TestRegroupeurHDFS(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dossier = chemin("DONNEES_V1")
        for nom in ("counts.parquet", "sequences.parquet"):
            if not (dossier / nom).is_file():
                raise unittest.SkipTest(f"Fichier HDFS_v1 absent : {dossier / nom}")

        filtre = [("split", "=", "test")]
        comptes = pd.read_parquet(
            dossier / "counts.parquet", columns=["block_id", "label", *EVENEMENTS], filters=filtre,
        ).set_index("block_id")
        sequences = pd.read_parquet(
            dossier / "sequences.parquet", columns=["block_id", "label", "events"], filters=filtre,
        ).set_index("block_id")

        # Contrôler les identifiants, leur ordre et les étiquettes avant le rejeu.
        pd.testing.assert_series_equal(comptes["label"], sequences["label"])
        cls.blocs = comptes.join(sequences["events"], validate="one_to_one")

    def verifier_compteurs(self, blocs):
        regroupeur = Regroupeur()
        nb_evenements = 0
        for bloc in blocs.itertuples():
            self.assertGreater(len(bloc.events), 0, bloc.Index)
            for numero in bloc.events:
                ligne = Ligne("2008-11-09T00:00:00Z", "rejeu", "datanode", "sequences.parquet",
                              "INFO", "", "", f"E{numero}", [bloc.Index], None)
                etat, = regroupeur.ajouter_ligne(ligne)
            attendus = {e: getattr(bloc, e) for e in EVENEMENTS}
            self.assertEqual(etat.block_id, bloc.Index)
            self.assertEqual(etat.compteurs, attendus, bloc.Index)
            self.assertEqual(etat.lignes_session, len(bloc.events), bloc.Index)
            nb_evenements += len(bloc.events)

        print(f"{len(blocs)} blocs dont {blocs['label'].sum()} anormaux, "
              f"{nb_evenements} événements, {len(blocs) * len(EVENEMENTS)} compteurs conformes")

    def test_echantillon(self):
        # Sélection déterministe sans consulter les prédictions des modèles.
        anormaux = self.blocs[self.blocs["label"] == 1].head(10)
        normaux = self.blocs[self.blocs["label"] == 0].head(5)
        self.assertEqual((len(anormaux), len(normaux)), (10, 5))
        self.verifier_compteurs(pd.concat([anormaux, normaux]))

    def test_partition_complete(self):
        # Effectifs du manifeste HDFS_v1, pour éviter de valider un extrait.
        self.assertEqual(len(self.blocs), 86_260)
        self.assertEqual(self.blocs["label"].sum(), 1_116)
        self.verifier_compteurs(self.blocs)
