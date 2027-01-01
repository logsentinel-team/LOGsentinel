// Appels REST vers l'API (docs/contrats.md, partie 10). En développement et dans Docker, /api mène à l'API.
import type { Alerte, EtatSimulateur, Ligne, Modeles, Noeud, Sante, Stats, StatutAlerte, TraceLiee } from "./types";

export const BASE_API = import.meta.env.VITE_API_URL ?? "/api";

export class ErreurApi extends Error {
  constructor(
    public statut: number,
    message: string,
  ) {
    super(message);
  }
}

async function appeler<T>(chemin: string, options?: RequestInit): Promise<T> {
  let reponse: Response;
  try {
    reponse = await fetch(`${BASE_API}${chemin}`, {
      ...options,
      headers: { "Content-Type": "application/json", ...options?.headers },
    });
  } catch {
    throw new ErreurApi(0, "API injoignable");
  }
  const corps = await reponse.json().catch(() => null);
  if (!reponse.ok) {
    const detail = corps?.detail;
    throw new ErreurApi(reponse.status, typeof detail === "string" ? detail : `Erreur ${reponse.status}`);
  }
  return corps as T;
}

function requete(parametres: Record<string, string | number | boolean | undefined>) {
  const p = new URLSearchParams();
  for (const [cle, valeur] of Object.entries(parametres)) {
    if (valeur !== undefined && valeur !== "") p.set(cle, String(valeur));
  }
  const texte = p.toString();
  return texte ? `?${texte}` : "";
}

export const api = {
  alertes: (p: { couleur?: string; statut?: string; type?: string; limite?: number } = {}) =>
    appeler<Alerte[]>(`/alertes${requete(p)}`),
  alerte: (id: string) => appeler<Alerte>(`/alertes/${encodeURIComponent(id)}`),
  changerStatut: (id: string, statut: StatutAlerte) =>
    appeler<Alerte>(`/alertes/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify({ statut }) }),
  logsAlerte: (id: string) => appeler<Ligne[]>(`/alertes/${encodeURIComponent(id)}/logs`),
  traceAlerte: (id: string) => appeler<TraceLiee>(`/alertes/${encodeURIComponent(id)}/trace`),
  noeuds: () => appeler<Noeud[]>("/noeuds"),
  logs: (p: { noeud?: string; niveau?: string; detections?: boolean; limite?: number } = {}) =>
    appeler<Ligne[]>(`/logs${requete(p)}`),
  stats: () => appeler<Stats>("/stats"),
  sante: () => appeler<Sante>("/sante"),
  modeles: () => appeler<Modeles>("/modeles"),
  demo: {
    etat: () => appeler<EtatSimulateur>("/demo/etat"),
    action: (action: "demarrer" | "pause" | "reinitialiser") => appeler<unknown>(`/demo/${action}`, { method: "POST" }),
    vitesse: (vitesse: number) => appeler<unknown>("/demo/vitesse", { method: "POST", body: JSON.stringify({ vitesse }) }),
    noeuds: (nombre: number) => appeler<unknown>("/demo/noeuds", { method: "POST", body: JSON.stringify({ nombre }) }),
    injecter: (type_panne: string, nombre: number) =>
      appeler<unknown>("/demo/injecter", { method: "POST", body: JSON.stringify({ type_panne, nombre }) }),
    arreterNoeud: (noeud_id: string) =>
      appeler<unknown>("/demo/arreter_noeud", { method: "POST", body: JSON.stringify({ noeud_id }) }),
  },
};

export function adresseDirect() {
  if (import.meta.env.VITE_WS_URL) return import.meta.env.VITE_WS_URL as string;
  const base = new URL(BASE_API, window.location.href);
  base.protocol = base.protocol === "https:" ? "wss:" : "ws:";
  return `${base.toString().replace(/\/$/, "")}/ws`;
}
