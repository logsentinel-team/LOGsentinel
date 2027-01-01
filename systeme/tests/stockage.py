class StockageMemoire:
    def __init__(self):
        self.data = {}

    def lire(self, alerte_id):
        return self.data.get(alerte_id)

    def ecrire(self, alerte):
        self.data[alerte.alerte_id] = alerte
