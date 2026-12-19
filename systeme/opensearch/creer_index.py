# Crée les 7 index de LOGsentinel dans OpenSearch (INF-02).
# Utilisation, depuis la racine du dépôt :  python systeme/opensearch/creer_index.py
# Option --refaire : supprime puis recrée les index (efface les données).
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from opensearchpy import OpenSearch
from systeme.commun.config import CONFIG, index

DOSSIER = Path(__file__).resolve().parent / "index"


def attendre(client, essais=30, pause=2):
    """Attend qu'OpenSearch réponde et que le cluster ne soit pas rouge."""
    for i in range(1, essais + 1):
        try:
            sante = client.cluster.health()
            if sante["status"] != "red":
                return
        except Exception:
            pass
        print(f"OpenSearch pas encore prêt, essai {i}/{essais}")
        time.sleep(pause)
    sys.exit("OpenSearch ne répond pas : vérifier docker compose ps")


def main():
    client = OpenSearch(CONFIG["OPENSEARCH_URL"])
    attendre(client)
    refaire = "--refaire" in sys.argv
    for fichier in sorted(DOSSIER.glob("*.json")):
        nom = index(fichier.stem)
        if client.indices.exists(index=nom):
            if not refaire:
                print(f"{nom} existe déjà")
                continue
            client.indices.delete(index=nom)
        client.indices.create(index=nom, body=json.loads(fichier.read_text(encoding="utf-8")))
        print(f"{nom} créé")


if __name__ == "__main__":
    main()