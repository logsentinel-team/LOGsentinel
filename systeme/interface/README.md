# Interface React (tâche UI)

Quatre écrans : Tableau de bord, Alertes, Détail d'une alerte, Démo et contrôle (UI-04 à UI-07). Les maquettes sont sur la page 7 du fichier draw.io de l'architecture.

Créer le projet ici avec Vite :

```
cd systeme/interface
npm create vite@latest . -- --template react
npm install
npm run dev
```

L'interface parle seulement à l'API (port 8000) : REST pour les listes, WebSocket `/ws` pour le direct. En attendant l'API, utiliser de faux JSON au format de `docs/contrats.md`, partie 7.
