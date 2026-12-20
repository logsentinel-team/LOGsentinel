"""Simulateur général (SIM-01, SIM-04, SIM-06, SIM-07).

Une horloge en temps du cluster pilote les sous-simulateurs.
Voir docs/contrats.md.
"""
import secrets
import time
from datetime import datetime, timedelta, timezone
import threading
import random
from queue import Queue
from systeme.commun.config import CONFIG, chemin

TYPES_PANNES = (
    "Data_corruptBlk",
    "Data_corruptMeta",
    "Data_cutBlk",
    "Data_cutMeta",
    "Data_lossBlk",
    "Data_lossMeta",
    "Net_disconnectDN",
    "Proc_killDN",
    "Proc_suspendDN",
    "Sys_deadDN",
    "Sys_panicDN",
)


class Simulateur:

    def __init__(self, vitesse=None, nb_datanodes=None):
        if vitesse is None:
            vitesse = int(CONFIG["VITESSE"])
        if nb_datanodes is None:
            nb_datanodes = int(CONFIG["NB_DATANODES"])
        self.x_session_s = int(CONFIG["X_SESSION_S"])
        if self.x_session_s < 1:
            raise ValueError("X_SESSION_S doit être un entier positif.")

        if type(vitesse) is not int or vitesse not in (1, 10, 100):
            raise ValueError("La vitesse doit être 1, 10 ou 100.")

        if (
            not isinstance(nb_datanodes, int)
            or isinstance(nb_datanodes, bool)
            or nb_datanodes < 1
        ):
            raise ValueError(
                "Le nombre de DataNodes doit être un entier positif."
            )

        self.verrou = threading.RLock()
        self.generation = 0
        self.thread_rejeu = None

        self.vitesse = vitesse
        self.nb_datanodes = nb_datanodes

        # SIM-01 : horloge du cluster
        self.etat = "arrete"
        self.heure_depart = datetime.now()
        self.temps_ecoule = 0.0
        self.dernier_instant = None

        # SIM-04 : gestion des sessions et des traces
        self.correspondance_sessions = {}
        self.compteurs_sessions = {}
        self.sessions_actives = {}
        self.sessions_anormales = set()
        self.taskid_sessions = {}
        self.sessions_traces_planifiees = set()
        self.file_traces_naturelles = Queue()
        self.thread_traces_naturelles = None

        # SIM-06 : empêcher le rejeu ou l'injection en double.
        self.blocs_rejoues = set()
        self.blocs_injectes = set()

        # SIM-03 : correspondance IP -> DataNode
        self.correspondance_ip = {}

        # SIM-07 : DataNodes arrêtés
        self.noeuds_arretes = set()
        self.noeuds_en_arret = set()

        # dans __init__ ET dans reinitialiser()
        self.heure_depart = datetime.now(timezone.utc)

    # SIM-01 : gestion de l'horloge

    def demarrer(self):
        with self.verrou:
            if self.etat == "en_cours":
                return

            premier_demarrage = self.etat == "arrete"
            if premier_demarrage:
                self.heure_depart = datetime.now(timezone.utc)
                self.temps_ecoule = 0.0

            self.dernier_instant = time.monotonic()
            self.etat = "en_cours"

            if premier_demarrage:
                self._lancer_rejeu_logs()

    def _lancer_rejeu_logs(self):
        from systeme.simulateur.logs import (
            charger_blocs_test,
            charger_blocs_anormaux,
            rejouer_logs,
        )

        # Les jeux sont extraits dans le dossier portant le nom de leur ZIP.
        chemin_logs = chemin("ZIP_HDFS_V1").with_suffix("") / "HDFS.log"
        chemin_counts = chemin("DONNEES_V1") / "counts.parquet"
        dossier_sortie = chemin("DOSSIER_LOGS")

        generation = self.generation

        def cible():
            try:
                blocs_test = charger_blocs_test(chemin_counts)
                blocs_anormaux = charger_blocs_anormaux(chemin_counts)
                nb = rejouer_logs(
                    chemin_logs, blocs_test, self, dossier_sortie,
                    generation=generation,
                    blocs_anormaux=blocs_anormaux,
                )
                print(f"[SIM-02] Rejeu terminé : {nb} lignes.")
            except Exception as erreur:
                print(f"[SIM-02] Rejeu interrompu : {erreur!r}")

        self.thread_rejeu = threading.Thread(target=cible, daemon=True)
        self.thread_rejeu.start()

    def pause(self):
        """Met l'horloge en pause."""
        with self.verrou:
            if self.etat != "en_cours":
                return

            maintenant = time.monotonic()
            duree_reelle = maintenant - self.dernier_instant

            self.temps_ecoule += duree_reelle * self.vitesse
            self.dernier_instant = None
            self.etat = "pause"

    def reinitialiser(self):
        with self.verrou:
            self.generation += 1  # l'ancien thread s'arrête tout seul
            self.etat = "arrete"
            self.heure_depart = datetime.now(timezone.utc)
            self.temps_ecoule = 0.0
            self.dernier_instant = None

            self.compteurs_sessions.clear()
            self.sessions_actives.clear()
            self.correspondance_sessions.clear()
            self.sessions_anormales.clear()
            self.sessions_traces_planifiees.clear()
            self.blocs_rejoues.clear()
            self.blocs_injectes.clear()
            self.taskid_sessions.clear()
            self.correspondance_ip.clear()
            self.noeuds_arretes.clear()
            self.noeuds_en_arret.clear()

            # Le démarrage suivant attend la fin du nettoyage.
            self._vider_sorties()

    def _vider_sorties(self):
        from systeme.simulateur.traces import reinitialiser_fichier_spans

        dossier = chemin("DOSSIER_LOGS")
        if dossier.exists():
            for fichier in dossier.rglob("*.log"):
                fichier.unlink(missing_ok=True)

        reinitialiser_fichier_spans()

    def changer_vitesse(self, vitesse):
        """Change la vitesse sans saut dans le temps simulé."""
        with self.verrou:
            if type(vitesse) is not int or vitesse not in (1, 10, 100):
                raise ValueError("La vitesse doit être 1, 10 ou 100.")

            if self.etat == "en_cours":
                maintenant = time.monotonic()
                duree_reelle = maintenant - self.dernier_instant

                # Comptabiliser l'ancienne vitesse avant le changement.
                self.temps_ecoule += duree_reelle * self.vitesse
                self.dernier_instant = maintenant

            self.vitesse = vitesse

    def heure_simulee(self):
        with self.verrou:
            temps = self.temps_ecoule
            if self.etat == "en_cours":
                temps += (time.monotonic() - self.dernier_instant) * self.vitesse
            return self.heure_depart + timedelta(seconds=temps)

    def changer_nb_datanodes(self, nombre):
        """Modifie le nombre de DataNodes lorsque le simulateur est arrêté."""
        if (
            not isinstance(nombre, int)
            or isinstance(nombre, bool)
            or nombre < 1
        ):
            raise ValueError(
                "Le nombre de DataNodes doit être un entier positif."
            )

        with self.verrou:
            if self.etat != "arrete":
                raise RuntimeError(
                    "Il faut arrêter le simulateur avant de modifier "
                    "le nombre de DataNodes."
                )

            self.nb_datanodes = nombre
            self.correspondance_ip.clear()

    # SIM-04 : gestion des sessions

    def creer_session(self, block_id):
        """Crée un nouvel identifiant de session pour un bloc."""
        if not isinstance(block_id, str) or not block_id.strip():
            raise ValueError("Le block_id ne peut pas être vide.")

        numero = self.compteurs_sessions.get(block_id, 0) + 1
        self.compteurs_sessions[block_id] = numero

        return f"{block_id}#{numero}"

    def associer_trace_normale(self, session_id):
        """Crée un trace_id simulé pour une session normale."""
        if not isinstance(session_id, str) or not session_id.strip():
            raise ValueError("Le session_id ne peut pas être vide.")

        if session_id in self.correspondance_sessions:
            return self.correspondance_sessions[session_id]

        trace_id = secrets.token_hex(8).upper()
        self.correspondance_sessions[session_id] = trace_id

        return trace_id

    def associer_trace_anormale(self, session_id, task_id):
        """
        Associe une session HDFS à une trace source TraceBench.

        Le trace_id de la session reste l'identifiant généré par
        associer_trace_normale(). Le TaskID sert à retrouver
        la trace source.
        """
        if not isinstance(session_id, str) or not session_id.strip():
            raise ValueError("Le session_id ne peut pas être vide.")

        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("Le TaskID ne peut pas être vide.")

        if session_id not in self.correspondance_sessions:
            raise ValueError(f"La session {session_id} n'existe pas.")

        if session_id in self.sessions_anormales:
            if self.taskid_sessions[session_id] != task_id:
                raise ValueError(
                    f"La session {session_id} possède déjà "
                    "une trace anormale."
                )

            return self.correspondance_sessions[session_id]

        self.taskid_sessions[session_id] = task_id
        self.sessions_anormales.add(session_id)

        return self.correspondance_sessions[session_id]

    def obtenir_session(self, block_id, horodatage):
        """Retourne la session active d'un bloc.

        Une nouvelle session est créée lors de la première activité
        du bloc ou après un silence supérieur à X_SESSION_S.
        Ce réglage doit rester celui du modèle entraîné (60 s).
        """
        if not isinstance(block_id, str) or not block_id.strip():
            raise ValueError("Le block_id ne peut pas être vide.")

        if not isinstance(horodatage, datetime):
            raise TypeError("L'horodatage doit être un datetime.")

        with self.verrou:
            session = self.sessions_actives.get(block_id)

            nouvelle_session = (
                session is None
                or horodatage - session["derniere_activite"]
                > timedelta(seconds=self.x_session_s)
            )

            if nouvelle_session:
                session_id = self.creer_session(block_id)
                trace_id = self.associer_trace_normale(session_id)

                self.sessions_actives[block_id] = {
                    "session_id": session_id,
                    "derniere_activite": horodatage
                }
            else:
                session_id = session["session_id"]
                trace_id = self.correspondance_sessions[session_id]

                # Ne pas faire reculer la dernière activité.
                if horodatage > session["derniere_activite"]:
                    session["derniere_activite"] = horodatage

            return session_id, trace_id

    def planifier_trace_naturelle(self, session_id, trace_id, heure_depart):
        """Programme au plus une trace naturelle par session."""
        with self.verrou:
            if (
                session_id in self.sessions_traces_planifiees
                or session_id in self.sessions_anormales
            ):
                return

            self.sessions_traces_planifiees.add(session_id)
            self.file_traces_naturelles.put((
                self.generation, session_id, trace_id, heure_depart
            ))

            if (
                self.thread_traces_naturelles is None
                or not self.thread_traces_naturelles.is_alive()
            ):
                self.thread_traces_naturelles = threading.Thread(
                    target=self._traiter_traces_naturelles,
                    daemon=True,
                )
                self.thread_traces_naturelles.start()

    def _traiter_traces_naturelles(self):
        """Prépare les traces sans bloquer le rejeu des lignes HDFS."""
        choix_par_type = {}
        types_disponibles = None

        while True:
            generation, session_id, trace_id, heure_depart = (
                self.file_traces_naturelles.get()
            )
            try:
                from systeme.simulateur.traces import (
                    lister_scenarios_anormaux,
                    preparer_trace_anormale,
                    lancer_trace_anormale,
                )

                with self.verrou:
                    if (
                        generation != self.generation
                        or session_id in self.sessions_anormales
                    ):
                        continue

                if types_disponibles is None:
                    scenarios = lister_scenarios_anormaux()
                    types_disponibles = [
                        t for t in TYPES_PANNES
                        if any(t.lower() in d.name.lower() for d in scenarios)
                    ]

                if not types_disponibles:
                    raise ValueError("Aucun type de panne TraceBench disponible.")

                type_panne = random.choice(types_disponibles)
                if type_panne not in choix_par_type:
                    choix_par_type[type_panne] = (
                        preparer_trace_anormale(type_panne)
                    )

                with self.verrou:
                    if (
                        generation != self.generation
                        or session_id in self.sessions_anormales
                    ):
                        continue

                    lancer_trace_anormale(
                        choix_par_type[type_panne],
                        session_id,
                        trace_id,
                        self,
                        heure_depart=heure_depart,
                        generation=generation,
                    )

            except Exception as erreur:
                print(f"[SIM-05] Trace naturelle {session_id} : {erreur}")
            finally:
                self.file_traces_naturelles.task_done()

    # SIM-06 : injection d'anomalies

    def injecter(self, type_panne, nombre=1, noeud_cible=None,
                 *, generation_attendue=None):
        """Injecte des blocs anormaux HDFS et leurs traces TraceBench.

        Ordre sûr : tout ce qui peut échouer (choix des traces) est fait
        AVANT d'écrire la moindre ligne de log. Ensuite seulement on écrit
        les logs, puis on lie chaque session à sa trace et on lance le
        rejeu des spans.
        """
        # Imports locaux pour éviter les éventuels imports circulaires.
        from systeme.simulateur.logs import (
            charger_blocs_anormaux,
            injecter_logs_anormaux,
        )
        from systeme.simulateur.traces import (
            lancer_trace_anormale,
            preparer_trace_anormale,
        )

        if type_panne not in TYPES_PANNES:
            raise ValueError(f"Type de panne invalide : {type_panne}")

        if (
            not isinstance(nombre, int)
            or isinstance(nombre, bool)
            or nombre < 1
        ):
            raise ValueError("Le nombre doit être un entier positif.")

        with self.verrou:
            if self.etat != "en_cours":
                raise RuntimeError(
                    "Le simulateur doit être démarré avant une injection."
                )
            if (
                generation_attendue is not None
                and generation_attendue != self.generation
            ):
                raise RuntimeError("Injection annulée : simulateur réinitialisé.")
            generation = self.generation

        chemin_logs = chemin("ZIP_HDFS_V1").with_suffix("") / "HDFS.log"
        chemin_counts = chemin("DONNEES_V1") / "counts.parquet"
        dossier_sortie = chemin("DOSSIER_LOGS")

        if not chemin_logs.exists():
            raise FileNotFoundError(
                f"Fichier HDFS.log introuvable : {chemin_logs}"
            )

        if not chemin_counts.exists():
            raise FileNotFoundError(
                f"Fichier counts.parquet introuvable : {chemin_counts}"
            )

        # Blocs anormaux du jeu TEST.
        blocs_anormaux = charger_blocs_anormaux(chemin_counts)

        if not blocs_anormaux:
            raise ValueError(
                "Aucun bloc anormal trouvé dans le jeu TEST."
            )


        # 1. Choisir et valider les traces. Si ça échoue (aucun scénario,
        #    dossier TraceBench absent...), rien n'a encore été écrit.
        traces_choisies = [
            preparer_trace_anormale(type_panne)
            for _ in range(nombre)
        ]

        # 2. Écrire immédiatement les logs des blocs anormaux.
        resultats = injecter_logs_anormaux(
            chemin_logs=chemin_logs,
            blocs_anormaux=blocs_anormaux,
            simulateur=self,
            dossier_sortie=dossier_sortie,
            nombre=nombre,
            noeud_cible=noeud_cible,
            generation=generation,
        )

        # 3. Lier chaque session à sa trace et lancer l'envoi des spans.
        #    Les logs sont déjà écrits : une erreur ici est signalée dans
        #    la réponse, elle ne fait plus échouer toute la requête.
        blocs = []

        for resultat, choix in zip(resultats, traces_choisies):
            bloc = dict(resultat)
            heure_injection = bloc.pop("_heure_injection")

            with self.verrou:
                if self.generation != generation:
                    bloc["trace"] = "annulee_reinitialisation"
                elif resultat["session_id"] in self.sessions_anormales:
                    bloc["trace"] = "session_deja_anormale"
                else:
                    try:
                        bloc["nombre_spans"] = lancer_trace_anormale(
                            choix,
                            resultat["session_id"],
                            resultat["trace_id"],
                            self,
                            mode_fichier=False,  # envoi réel au collecteur
                            heure_depart=heure_injection,
                            generation=generation,
                        )
                        bloc["trace"] = "lancee"
                    except ValueError as erreur:
                        bloc["trace"] = "erreur"
                        bloc["erreur_trace"] = str(erreur)

            blocs.append(bloc)

        return {
            "type_panne": type_panne,
            "nombre_injecte": len(blocs),
            "blocs": blocs,
        }

    # SIM-07 : arrêt d'un DataNode

    def arreter_noeud(self, noeud_id):
        """Injecte Proc_killDN, puis rend le DataNode silencieux.

        Une réservation empêche deux arrêts simultanés du même nœud.
        La génération interdit qu'une ancienne demande arrête un nœud
        dans une nouvelle simulation.
        """
        with self.verrou:
            if self.etat != "en_cours":
                raise RuntimeError(
                    "Le simulateur doit être démarré pour arrêter un DataNode."
                )

            noeuds_valides = {
                f"datanode-{i:02d}"
                for i in range(1, self.nb_datanodes + 1)
            }

            if noeud_id not in noeuds_valides:
                raise ValueError(
                    f"DataNode invalide : {noeud_id}. "
                    f"Nœuds disponibles : {sorted(noeuds_valides)}"
                )

            if noeud_id in self.noeuds_arretes:
                raise ValueError(f"Le DataNode {noeud_id} est déjà arrêté.")

            if noeud_id in self.noeuds_en_arret:
                raise RuntimeError(
                    f"Un arrêt du DataNode {noeud_id} est déjà en cours."
                )

            generation = self.generation
            self.noeuds_en_arret.add(noeud_id)

        try:
            # Préparer et injecter la panne hors du verrou de contrôle.
            resultat = self.injecter(
                type_panne="Proc_killDN",
                nombre=1,
                noeud_cible=noeud_id,
                generation_attendue=generation,
            )

            with self.verrou:
                if self.generation != generation:
                    raise RuntimeError("Arrêt annulé : simulateur réinitialisé.")

                # Le nœud ne devient silencieux qu'après une injection réussie.
                self.noeuds_arretes.add(noeud_id)

                return {
                    "noeud_id": noeud_id,
                    "etat": "arrete",
                    "type_panne": "Proc_killDN",
                    "injection": resultat,
                }

        finally:
            with self.verrou:
                # Ne pas retirer une réservation d'une nouvelle simulation.
                if self.generation == generation:
                    self.noeuds_en_arret.discard(noeud_id)
