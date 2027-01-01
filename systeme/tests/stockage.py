class StockageMemoire:
    def __init__(self):
        self.data = {}

    def lire(self, alert_id):
        return self.data.get(alert_id)

    def ecrire(self, alerte):
        self.data[alerte.alert_id] = alerte