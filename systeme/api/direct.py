"""Direct de l'interface (UI-02) : WebSocket /ws.

Une boucle regarde OpenSearch chaque seconde tant qu'au moins un navigateur est connecté, et envoie ce qui a changé.
Messages (docs/contrats.md, partie 10) : {"type": ..., "donnees": ...} avec type parmi
  alerte     une alerte créée ou mise à jour (objet complet)
  detection  une nouvelle détection
  lignes     les dernières lignes arrivées (échantillon, les plus récentes en premier)
  noeuds     l'état de tous les nœuds, toutes les 2 s
  stats      les chiffres du tableau de bord, toutes les 2 s
"""
import asyncio
from collections import deque

from fastapi import WebSocket, WebSocketDisconnect

PAUSE_S = 1.0
LIGNES_PAR_ENVOI = 50


class Direct:
    def __init__(self, depot):
        self.depot = depot
        self.clients = set()
        self.curseur_alertes = None       # heure du cluster de la dernière alerte vue
        self.vues_alertes = {}            # alerte_id -> mis_a_jour_le déjà envoyé
        self.curseur_detections = None
        self.detections_vues = deque(maxlen=5000)
        self.curseur_lignes = None        # heure réelle d'arrivée de la dernière ligne envoyée
        self.tour = 0

    async def accueillir(self, ws: WebSocket):
        await ws.accept()
        self.clients.add(ws)
        try:
            while True:
                await ws.receive_text()   # le navigateur n'envoie rien d'utile ; on garde la connexion ouverte
        except WebSocketDisconnect:
            pass
        finally:
            self.clients.discard(ws)

    async def diffuser(self, type_message, donnees):
        message = {"type": type_message, "donnees": donnees}
        for ws in list(self.clients):
            try:
                await ws.send_json(message)
            except Exception:
                self.clients.discard(ws)

    def _nouvelles_alertes(self):
        nouvelles = []
        for alerte in self.depot.alertes_modifiees(self.curseur_alertes):
            if self.vues_alertes.get(alerte["alerte_id"]) != alerte["mis_a_jour_le"]:
                self.vues_alertes[alerte["alerte_id"]] = alerte["mis_a_jour_le"]
                nouvelles.append(alerte)
            self.curseur_alertes = alerte["mis_a_jour_le"]
        return nouvelles

    def _nouvelles_detections(self):
        nouvelles = []
        for det in self.depot.detections_modifiees(self.curseur_detections):
            if det["detection_id"] not in self.detections_vues:
                self.detections_vues.append(det["detection_id"])
                nouvelles.append(det)
            self.curseur_detections = det["horodatage"]
        return nouvelles

    def _nouvelles_lignes(self):
        lignes = self.depot.logs_recents(apres=self.curseur_lignes, limite=LIGNES_PAR_ENVOI)
        if lignes:
            self.curseur_lignes = lignes[0]["ingere_le"]
        return lignes

    def _rattraper(self):
        """Sans navigateur connecté, on avance les curseurs pour ne pas tout renvoyer à la prochaine connexion."""
        for alerte in self.depot.alertes_modifiees(self.curseur_alertes):
            self.vues_alertes[alerte["alerte_id"]] = alerte["mis_a_jour_le"]
            self.curseur_alertes = alerte["mis_a_jour_le"]
        for det in self.depot.detections_modifiees(self.curseur_detections):
            self.detections_vues.append(det["detection_id"])
            self.curseur_detections = det["horodatage"]
        derniere = self.depot.derniere_ligne()
        if derniere:
            self.curseur_lignes = derniere["ingere_le"]

    async def un_tour(self):
        if not self.clients:
            await asyncio.to_thread(self._rattraper)
            return
        for alerte in await asyncio.to_thread(self._nouvelles_alertes):
            await self.diffuser("alerte", alerte)
        for det in await asyncio.to_thread(self._nouvelles_detections):
            await self.diffuser("detection", det)
        lignes = await asyncio.to_thread(self._nouvelles_lignes)
        if lignes:
            await self.diffuser("lignes", lignes)
        self.tour += 1
        if self.tour % 2 == 1:
            await self.diffuser("noeuds", await asyncio.to_thread(self.depot.noeuds))
            await self.diffuser("stats", await asyncio.to_thread(self.depot.stats))

    async def boucle(self):
        try:
            await asyncio.to_thread(self._rattraper)   # au démarrage, on ne renvoie pas l'historique
        except Exception as erreur:
            print(f"Direct : OpenSearch pas encore prêt ({type(erreur).__name__})")
        while True:
            try:
                await self.un_tour()
            except Exception as erreur:
                # OpenSearch absent ou index pas encore créés : on réessaie au tour suivant
                print(f"Direct : tour ignoré ({type(erreur).__name__}: {erreur})")
            await asyncio.sleep(PAUSE_S)
