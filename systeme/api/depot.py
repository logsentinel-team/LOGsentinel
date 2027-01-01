"""Accès à OpenSearch pour l'API (UI-01). Toutes les lectures et écritures de l'API passent par ici.

Deux horloges existent dans les index (docs/contrats.md, partie 2) :
- l'heure du cluster (horodatage, cree_le, mis_a_jour_le, debut, fin), écrite par le simulateur et accélérée
  selon la vitesse : on ne la compare jamais à l'heure de la machine, on se cale sur la dernière valeur connue ;
- l'heure réelle d'arrivée (ingere_le), écrite par l'adaptateur : elle sert pour les débits en direct.
"""
from datetime import datetime, timedelta, timezone

from opensearchpy import NotFoundError

from systeme.commun.config import index

SOURCES_REGLES = ("regle_jamais_vu", "regle_maximum")
DIAGNOSTICS_FAITS = ("ok", "trace_incomplete", "incertain")


def maintenant():
    return datetime.now(timezone.utc)


def iso(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def lire_date(texte):
    return datetime.fromisoformat(texte.replace("Z", "+00:00"))


def en_ms(moment):
    return int(moment.timestamp() * 1000)


def resume_detection(detection):
    """Phrase courte pour une détection, affichée à côté d'une ligne de log."""
    evenement = detection.get("evenement") or (detection.get("details") or {}).get("evenement")
    source = detection.get("source")
    if source == "regle_jamais_vu":
        return f"Règle : {evenement} jamais vu"
    if source == "regle_maximum":
        return f"Règle : {evenement} au-dessus du maximum"
    if source == "deeplog":
        return f"DeepLog : {evenement} inattendu"
    return "One-Class SVM : session anormale"


class Depot:
    def __init__(self, client):
        self.client = client

    # --- outils ---
    def _chercher(self, nom, corps):
        return self.client.search(index=index(nom), body=corps)

    def _compter(self, nom, requete=None):
        return self.client.count(index=index(nom), body={"query": requete or {"match_all": {}}})["count"]

    @staticmethod
    def _sources(reponse):
        return [hit["_source"] for hit in reponse["hits"]["hits"]]

    def _plus_recent(self, nom, champ, requete=None):
        """Valeur la plus récente d'un champ date (heure du cluster), ou None si l'index est vide."""
        corps = {"size": 1, "sort": [{champ: {"order": "desc"}}], "_source": [champ],
                 "query": requete or {"exists": {"field": champ}}}
        docs = self._sources(self._chercher(nom, corps))
        return lire_date(docs[0][champ]) if docs and docs[0].get(champ) else None

    def _histogramme(self, nom, champ, debut, fin, pas_s, filtres=(), sous_aggs=None):
        agg = {"date_histogram": {"field": champ, "fixed_interval": f"{pas_s}s", "min_doc_count": 0,
                                  "extended_bounds": {"min": en_ms(debut), "max": en_ms(fin)}}}
        if sous_aggs:
            agg["aggs"] = sous_aggs
        requete = {"bool": {"filter": [{"range": {champ: {"gte": iso(debut), "lte": iso(fin)}}}, *filtres]}}
        reponse = self._chercher(nom, {"size": 0, "query": requete, "aggs": {"h": agg}})
        return reponse["aggregations"]["h"]["buckets"]

    # --- alertes ---
    def alertes(self, couleur=None, statut=None, type_panne=None, limite=50):
        filtres = []
        if couleur:
            filtres.append({"term": {"couleur": couleur}})
        if statut:
            filtres.append({"terms": {"statut": statut.split(",")}})
        if type_panne:
            filtres.append({"term": {"diagnostic.type": type_panne}})
        corps = {"query": {"bool": {"filter": filtres}}, "sort": [{"mis_a_jour_le": {"order": "desc"}}],
                 "size": limite}
        return self._sources(self._chercher("alertes", corps))

    def alerte(self, alerte_id):
        try:
            return self.client.get(index=index("alertes"), id=alerte_id)["_source"]
        except NotFoundError:
            return None

    def changer_statut(self, alerte_id, statut):
        self.client.update(index=index("alertes"), id=alerte_id, body={"doc": {"statut": statut}}, refresh=True)
        return self.alerte(alerte_id)

    def alertes_modifiees(self, depuis, limite=100):
        """Alertes mises à jour depuis une heure du cluster (pour le direct)."""
        requete = {"range": {"mis_a_jour_le": {"gte": depuis}}} if depuis else {"match_all": {}}
        corps = {"query": requete, "sort": [{"mis_a_jour_le": {"order": "asc"}}], "size": limite}
        return self._sources(self._chercher("alertes", corps))

    # --- lignes, traces, détections ---
    def logs_du_bloc(self, block_id, limite=500):
        corps = {"query": {"term": {"block_ids": block_id}}, "sort": [{"horodatage": {"order": "asc"}}],
                 "size": limite}
        return self._sources(self._chercher("logs", corps))

    def trace(self, trace_id):
        try:
            doc = self.client.get(index=index("traces"), id=trace_id)["_source"]
        except NotFoundError:
            doc = None
        corps = {"query": {"term": {"trace_id": trace_id}}, "sort": [{"debut": {"order": "asc"}}], "size": 1000}
        return {"trace_id": trace_id, "trace": doc, "spans": self._sources(self._chercher("spans", corps))}

    def detections_modifiees(self, depuis, limite=200):
        requete = {"range": {"horodatage": {"gte": depuis}}} if depuis else {"match_all": {}}
        corps = {"query": requete, "sort": [{"horodatage": {"order": "asc"}}], "size": limite}
        return self._sources(self._chercher("detections", corps))

    def marquer_detections(self, lignes):
        """Ajoute à chaque ligne la détection qu'elle a déclenchée (même bloc, même événement), s'il y en a une."""
        blocs = sorted({bloc for ligne in lignes for bloc in ligne.get("block_ids") or []})
        if not blocs:
            return lignes
        corps = {"query": {"bool": {"filter": [{"terms": {"block_id": blocs}},
                                               {"exists": {"field": "evenement"}}]}}, "size": 1000}
        par_cle = {}
        for det in self._sources(self._chercher("detections", corps)):
            cle = (det["block_id"], det.get("evenement"))
            if cle not in par_cle or det.get("couleur") == "rouge":
                par_cle[cle] = det
        for ligne in lignes:
            for bloc in ligne.get("block_ids") or []:
                det = par_cle.get((bloc, ligne.get("evenement")))
                if det:
                    ligne["detection"] = {"source": det["source"], "couleur": det["couleur"],
                                          "resume": resume_detection(det)}
                    break
        return lignes

    def logs_recents(self, noeud=None, niveau=None, apres=None, limite=100, detections_seules=False):
        """Les dernières lignes arrivées (heure réelle d'arrivée), les plus récentes en premier."""
        filtres = []
        if noeud:
            filtres.append({"term": {"noeud_id": noeud}})
        if niveau:
            filtres.append({"term": {"niveau": niveau}})
        if apres:
            filtres.append({"range": {"ingere_le": {"gt": apres}}})
        taille = min(limite * 10, 2000) if detections_seules else limite
        corps = {"query": {"bool": {"filter": filtres}}, "sort": [{"ingere_le": {"order": "desc"}}], "size": taille}
        lignes = self.marquer_detections(self._sources(self._chercher("logs", corps)))
        if detections_seules:
            lignes = [ligne for ligne in lignes if ligne.get("detection")]
        return lignes[:limite]

    # --- nœuds ---
    def noeuds(self):
        docs = self._sources(self._chercher("noeuds", {"query": {"match_all": {}}, "size": 100,
                                                        "sort": [{"noeud_id": {"order": "asc"}}]}))
        fin = maintenant()
        debut = fin - timedelta(minutes=10)
        aggs = {"par_noeud": {"terms": {"field": "noeud_id", "size": 100}, "aggs": {
            "h": {"date_histogram": {"field": "ingere_le", "fixed_interval": "30s", "min_doc_count": 0,
                                     "extended_bounds": {"min": en_ms(debut), "max": en_ms(fin)}}},
            "minute": {"filter": {"range": {"ingere_le": {"gte": iso(fin - timedelta(seconds=60))}}}}}}}
        requete = {"range": {"ingere_le": {"gte": iso(debut), "lte": iso(fin)}}}
        reponse = self._chercher("logs", {"size": 0, "query": requete, "aggs": aggs})
        activite = {b["key"]: b for b in reponse["aggregations"]["par_noeud"]["buckets"]}
        for doc in docs:
            b = activite.get(doc["noeud_id"])
            doc["lignes_par_seconde"] = round(b["minute"]["doc_count"] / 60, 1) if b else 0.0
            doc["activite"] = [round(x["doc_count"] / 30, 2) for x in b["h"]["buckets"]] if b else []
        return docs

    # --- chiffres du tableau de bord ---
    def stats(self):
        fin = maintenant()
        non_resolue = {"bool": {"must_not": [{"term": {"statut": "resolue"}}]}}

        def alertes_de(couleur):
            return self._compter("alertes", {"bool": {"filter": [{"term": {"couleur": couleur}}, non_resolue]}})

        noeuds = self._sources(self._chercher("noeuds", {"query": {"match_all": {}}, "size": 100}))
        debit = self._histogramme("logs", "ingere_le", fin - timedelta(minutes=10), fin, 30)

        # Détections : fenêtre de 12 minutes du cluster, calée sur la dernière détection connue
        derniere = self._plus_recent("detections", "horodatage")
        par_minute = []
        if derniere:
            seaux = self._histogramme("detections", "horodatage", derniere - timedelta(minutes=12), derniere, 60,
                                      sous_aggs={"source": {"terms": {"field": "source", "size": 10}}})
            for seau in seaux:
                n = {b["key"]: b["doc_count"] for b in seau["source"]["buckets"]}
                par_minute.append({"t": iso(datetime.fromtimestamp(seau["key"] / 1000, timezone.utc)),
                                   "deeplog": n.get("deeplog", 0),
                                   "regles": sum(n.get(s, 0) for s in SOURCES_REGLES),
                                   "ocsvm": n.get("ocsvm", 0)})

        types = self._chercher("alertes", {"size": 0, "query": {"terms": {"diagnostic.statut": ["ok", "trace_incomplete"]}},
                                           "aggs": {"t": {"terms": {"field": "diagnostic.type", "size": 20}}}})
        return {
            "lignes_par_seconde": round(self._compter("logs", {"range": {"ingere_le": {
                "gte": iso(fin - timedelta(seconds=60))}}}) / 60, 1),
            "alertes_rouges": alertes_de("rouge"),
            "alertes_orange": alertes_de("orange"),
            "alertes_resolues": self._compter("alertes", {"term": {"statut": "resolue"}}),
            "noeuds_actifs": sum(1 for n in noeuds if n.get("etat") == "actif"),
            "noeuds_total": len(noeuds),
            "datanodes_total": sum(1 for n in noeuds if n.get("role") == "datanode"),
            "sessions_notees": self._compter("sessions"),
            "debit": [{"t": iso(datetime.fromtimestamp(s["key"] / 1000, timezone.utc)),
                       "lignes_par_seconde": round(s["doc_count"] / 30, 2)} for s in debit],
            "detections_par_minute": par_minute,
            "types_panne": [{"type": b["key"], "nombre": b["doc_count"]} for b in types["aggregations"]["t"]["buckets"]],
        }

    # --- santé ---
    def etat_opensearch(self):
        try:
            return self.client.cluster.health()["status"]
        except Exception:
            return None

    def derniere_ligne(self):
        docs = self._sources(self._chercher("logs", {"size": 1, "sort": [{"ingere_le": {"order": "desc"}}],
                                                     "_source": ["ingere_le", "noeud_id"]}))
        return docs[0] if docs else None

    def chemin_donnees(self):
        """Combien de documents à chaque étape, depuis la création des index."""
        return {
            "lignes": self._compter("logs"),
            "sessions": self._compter("sessions"),
            "detections": self._compter("detections"),
            "alertes": self._compter("alertes"),
            "diagnostics": self._compter("alertes", {"terms": {"diagnostic.statut": list(DIAGNOSTICS_FAITS)}}),
        }
