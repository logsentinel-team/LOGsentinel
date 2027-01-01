# Interface LogSentinel (tâche UI)

Application React qui montre en direct ce que fait le système : lignes reçues, détections, alertes expliquées,
diagnostic du type de panne, et le pilotage du simulateur pendant la démonstration. Elle parle seulement à l'API
(`systeme/api/`) : REST pour les listes, WebSocket `/ws` pour le direct. Les formats sont ceux de
`docs/contrats.md` (parties 3 à 7 et 10).

Les écrans suivent la maquette Figma de l'équipe (pages Fondations, Composants, Écrans, Fenêtres et états).

## Écrans

| Adresse | Écran | Tâche |
|---|---|---|
| `/` | Tableau de bord : chiffres clés, débit, détections par minute, nœuds, dernières alertes | UI-04 |
| `/flux` | Flux en direct : lignes reçues avec les détections surlignées, filtres par nœud et niveau | UI-04 |
| `/noeuds` | Nœuds du cluster : état (actif, silencieux, arrêté) et activité de chaque nœud | UI-04 |
| `/alertes` | Liste des alertes avec filtres (rouges, suspectes, résolues), type de panne et recherche de bloc | UI-05 |
| `/alertes/:id` | Détail d'une alerte : diagnostic, raisons SHAP, fiche, historique, lignes du bloc, étapes de la trace | UI-06 |
| `/demo` | Démo et contrôle : lecture, vitesse, nombre de DataNodes, injection de pannes, arrêt d'un DataNode | UI-07 |
| `/sante` | Santé du système : état de chaque service et chemin des données | UI-07 |
| `/modeles` | Modèles figés et leurs résultats sur la partie test, choix de X | UI-07 |

## Lancer

Dans Docker, l'interface fait partie du lancement normal : `docker compose up -d --build` puis
http://localhost:5173. nginx sert les fichiers construits et relaie `/api/...` vers le conteneur `api`.

Pour travailler sur le code (Node 20 ou plus) :

```
cd systeme/interface
npm install
npm run dev          http://localhost:5173, /api est relayé vers http://localhost:8000
npm run verifier     contrôle des types TypeScript
npm run build        construit dist/
```

Si l'API tourne ailleurs : `API_URL=http://autre-machine:8000 npm run dev`.

Pour voir les écrans sans tout le système, remplir OpenSearch avec les données de démonstration
(`python outils/donnees_demo.py`, voir `systeme/api/README.md`), lancer l'API, puis `npm run dev`.

## Organisation du code

| Dossier | Contenu |
|---|---|
| `src/lib/` | types du contrat (`types.ts`), appels à l'API (`api.ts`), connexion WebSocket et données partagées (`direct.tsx`), formats des nombres et des heures (`format.ts`), libellés en français (`libelles.ts`) |
| `src/components/` | briques communes (`ui.tsx`), barre latérale et en-tête (`mise-en-page.tsx`), cartes, notifications, fenêtre d'injection |
| `src/pages/` | un fichier par écran, chargé à la première visite |
| `src/index.css` | couleurs, ombres et polices reprises de la page Fondations de la maquette |

## Points à connaître

- Deux horloges : les heures affichées pour les alertes et les lignes sont celles du cluster simulé (accélérées
  par la vitesse du simulateur). Elles sont montrées en HH:MM:SS, jamais en « il y a ». Seuls le débit et
  l'activité des nœuds utilisent l'heure d'arrivée réelle (`ingere_le`).
- Le compteur rouge de la barre latérale est le nombre d'alertes rouges non résolues (`/stats`).
- Si le simulateur ne répond pas, l'écran Démo l'indique et désactive les commandes ; le reste marche.
- Le journal des actions de l'écran Démo reste dans l'onglet du navigateur (sessionStorage).
