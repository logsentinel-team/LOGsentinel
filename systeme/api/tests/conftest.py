import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from outils.donnees_demo import generer  # noqa: E402
from systeme.api import main  # noqa: E402
from systeme.api.tests.fausse_opensearch import FausseOpenSearch  # noqa: E402
from systeme.commun.config import index  # noqa: E402

NOMS = ("logs", "spans", "traces", "sessions", "detections", "alertes", "noeuds")


@pytest.fixture
def donnees():
    return generer()


@pytest.fixture
def client_os(donnees):
    faux = FausseOpenSearch()
    faux.creer(*[index(n) for n in NOMS])
    for nom, liste in donnees.items():
        for doc_id, doc in liste:
            faux.index(index(nom), dict(doc), doc_id)
    main.depot.client = faux
    return faux


@pytest.fixture
def api(client_os):
    from fastapi.testclient import TestClient
    with TestClient(main.app) as client:
        yield client
