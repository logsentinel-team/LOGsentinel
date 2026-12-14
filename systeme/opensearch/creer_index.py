# Crée les 7 index de LOGsentinel dans OpenSearch (INF-02).
# Utilisation, depuis la racine du dépôt :  python systeme/opensearch/creer_index.py
# Option --refaire : supprime puis recrée les index (efface les données).
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from opensearchpy import OpenSearch
from systeme.commun.config import CONFIG, index

DOSSIER = Path(__file__).resolve().parent / "index"


def main():
    client = OpenSearch(CONFIG["OPENSEARCH_URL"])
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
