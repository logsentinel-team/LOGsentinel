"""Faux client OpenSearch en mémoire pour les tests de l'API.

Il comprend seulement la partie du langage de requête que l'API utilise : match_all, term, terms, range, exists,
bool (filter, must, must_not), tri, taille, et les agrégations terms, date_histogram et filter.
"""
from datetime import datetime, timezone

from opensearchpy.exceptions import NotFoundError


def _valeur(doc, champ):
    for morceau in champ.split("."):
        if not isinstance(doc, dict):
            return None
        doc = doc.get(morceau)
    return doc


def _comparable(v):
    if isinstance(v, str) and len(v) >= 19 and v[4] == "-" and v[10] == "T":
        return datetime.fromisoformat(v.replace("Z", "+00:00"))
    if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 10**11:
        return datetime.fromtimestamp(v / 1000, timezone.utc)
    return v


def _correspond(doc, requete):
    if not requete or "match_all" in requete:
        return True
    if "bool" in requete:
        b = requete["bool"]
        tous = list(b.get("filter", [])) + list(b.get("must", []))
        if isinstance(b.get("filter"), dict):
            tous = [b["filter"]] + list(b.get("must", []))
        if not all(_correspond(doc, r) for r in tous):
            return False
        if any(_correspond(doc, r) for r in b.get("must_not", [])):
            return False
        return True
    if "term" in requete:
        champ, attendu = next(iter(requete["term"].items()))
        attendu = attendu["value"] if isinstance(attendu, dict) else attendu
        v = _valeur(doc, champ)
        return attendu in v if isinstance(v, list) else v == attendu
    if "terms" in requete:
        champ, attendus = next(iter(requete["terms"].items()))
        v = _valeur(doc, champ)
        valeurs = v if isinstance(v, list) else [v]
        return any(x in attendus for x in valeurs)
    if "exists" in requete:
        v = _valeur(doc, requete["exists"]["field"])
        return v is not None and v != []
    if "range" in requete:
        champ, bornes = next(iter(requete["range"].items()))
        v = _valeur(doc, champ)
        if v is None:
            return False
        v = _comparable(v)
        for op, borne in bornes.items():
            borne = _comparable(borne)
            if op == "gte" and not v >= borne or op == "gt" and not v > borne \
                    or op == "lte" and not v <= borne or op == "lt" and not v < borne:
                return False
        return True
    raise ValueError(f"Requête non gérée par le faux client : {requete}")


def _agreger(docs, definitions):
    resultat = {}
    for nom, definition in (definitions or {}).items():
        sous = definition.get("aggs")
        if "terms" in definition:
            champ, taille = definition["terms"]["field"], definition["terms"].get("size", 10)
            groupes = {}
            for doc in docs:
                v = _valeur(doc, champ)
                for x in (v if isinstance(v, list) else [v]):
                    if x is not None:
                        groupes.setdefault(x, []).append(doc)
            tries = sorted(groupes.items(), key=lambda g: (-len(g[1]), str(g[0])))[:taille]
            resultat[nom] = {"buckets": [{"key": k, "doc_count": len(g), **_agreger(g, sous)} for k, g in tries]}
        elif "date_histogram" in definition:
            d = definition["date_histogram"]
            pas = int(d["fixed_interval"].rstrip("s")) * 1000
            groupes = {}
            for doc in docs:
                v = _valeur(doc, d["field"])
                if v is not None:
                    t = int(_comparable(v).timestamp() * 1000) // pas * pas
                    groupes.setdefault(t, []).append(doc)
            bornes = d.get("extended_bounds")
            if bornes:
                debut, fin = bornes["min"] // pas * pas, bornes["max"] // pas * pas
                cles = list(range(debut, fin + 1, pas))
            else:
                cles = sorted(groupes)
            resultat[nom] = {"buckets": [{"key": k, "doc_count": len(groupes.get(k, [])),
                                          **_agreger(groupes.get(k, []), sous)} for k in cles]}
        elif "filter" in definition:
            choisis = [doc for doc in docs if _correspond(doc, definition["filter"])]
            resultat[nom] = {"doc_count": len(choisis), **_agreger(choisis, sous)}
        else:
            raise ValueError(f"Agrégation non gérée : {definition}")
    return resultat


class _Cluster:
    def __init__(self, parent):
        self.parent = parent

    def health(self):
        if self.parent.en_panne:
            raise ConnectionError("OpenSearch arrêté")
        return {"status": "green"}


class FausseOpenSearch:
    def __init__(self):
        self.index_ = {}
        self.en_panne = False
        self.cluster = _Cluster(self)
        self._compteur = 0

    def _docs(self, index):
        if self.en_panne:
            raise ConnectionError("OpenSearch arrêté")
        if index not in self.index_:
            raise NotFoundError(404, "index_not_found_exception", {"index": index})
        return self.index_[index]

    def creer(self, *noms):
        for nom in noms:
            self.index_.setdefault(nom, {})

    def index(self, index, body, id=None, refresh=None):
        self._compteur += 1
        id = id or f"auto{self._compteur}"
        self._docs(index)[id] = dict(body)
        return {"_id": id, "result": "created"}

    def get(self, index, id):
        docs = self._docs(index)
        if id not in docs:
            raise NotFoundError(404, "not_found", {"_id": id})
        return {"_id": id, "_source": docs[id]}

    def update(self, index, id, body, refresh=None):
        docs = self._docs(index)
        if id not in docs:
            raise NotFoundError(404, "document_missing_exception", {"_id": id})
        docs[id].update(body["doc"])
        return {"_id": id, "result": "updated"}

    def count(self, index, body=None):
        requete = (body or {}).get("query")
        return {"count": sum(1 for d in self._docs(index).values() if _correspond(d, requete))}

    def search(self, index, body):
        docs = [(i, d) for i, d in self._docs(index).items() if _correspond(d, body.get("query"))]
        for regle in reversed(body.get("sort", [])):
            champ, sens = next(iter(regle.items()))
            inverse = (sens.get("order") if isinstance(sens, dict) else sens) == "desc"
            presents = [x for x in docs if _valeur(x[1], champ) is not None]
            absents = [x for x in docs if _valeur(x[1], champ) is None]
            presents.sort(key=lambda x: _comparable(_valeur(x[1], champ)), reverse=inverse)
            docs = presents + absents
        taille = body.get("size", 10)
        reponse = {"hits": {"total": {"value": len(docs)},
                            "hits": [{"_id": i, "_source": d} for i, d in docs[:taille]]}}
        if body.get("aggs"):
            reponse["aggregations"] = _agreger([d for _, d in docs], body["aggs"])
        return reponse

    def bulk(self, body, refresh=None):
        items = []
        for action, doc in zip(body[::2], body[1::2]):
            meta = action["index"]
            items.append({"index": self.index(meta["_index"], doc, meta.get("_id"))})
        return {"errors": False, "items": items}
