// Connexion en direct à l'API : WebSocket /ws (UI-02), plus l'état de santé et du simulateur, lus régulièrement.
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { adresseDirect, api } from "./api";
import type { Alerte, Detection, EtatSimulateur, Ligne, MessageDirect, Noeud, Sante, Stats } from "./types";

type Ecouteur = (message: MessageDirect) => void;

interface EtatDirect {
  connecte: boolean;
  stats: Stats | null;
  noeuds: Noeud[] | null;
  sante: Sante | null;
  simulateur: EtatSimulateur | null;
  ecouter: (ecouteur: Ecouteur) => () => void;
  rafraichirSimulateur: () => void;
}

const Contexte = createContext<EtatDirect | null>(null);

export function FournisseurDirect({ children }: { children: ReactNode }) {
  const [connecte, setConnecte] = useState(false);
  const [stats, setStats] = useState<Stats | null>(null);
  const [noeuds, setNoeuds] = useState<Noeud[] | null>(null);
  const [sante, setSante] = useState<Sante | null>(null);
  const [simulateur, setSimulateur] = useState<EtatSimulateur | null>(null);
  const ecouteurs = useRef(new Set<Ecouteur>());

  const ecouter = useCallback((ecouteur: Ecouteur) => {
    ecouteurs.current.add(ecouteur);
    return () => {
      ecouteurs.current.delete(ecouteur);
    };
  }, []);

  const rafraichirSimulateur = useCallback(() => {
    api.demo.etat().then(setSimulateur, () => setSimulateur(null));
  }, []);

  // Premières valeurs par REST, sans attendre le premier message du direct
  useEffect(() => {
    api.stats().then(setStats, () => undefined);
    api.noeuds().then(setNoeuds, () => undefined);
  }, []);

  // Santé toutes les 10 s, état du simulateur toutes les 5 s
  useEffect(() => {
    const lireSante = () => api.sante().then(setSante, () => setSante(null));
    lireSante();
    rafraichirSimulateur();
    const a = setInterval(lireSante, 10_000);
    const b = setInterval(rafraichirSimulateur, 5_000);
    return () => {
      clearInterval(a);
      clearInterval(b);
    };
  }, [rafraichirSimulateur]);

  // WebSocket, reconnecté automatiquement (1 s, 2 s, 4 s... jusqu'à 10 s)
  useEffect(() => {
    let ws: WebSocket | null = null;
    let attente = 1000;
    let minuterie: ReturnType<typeof setTimeout>;
    let fini = false;

    const ouvrir = () => {
      ws = new WebSocket(adresseDirect());
      ws.onopen = () => {
        setConnecte(true);
        attente = 1000;
      };
      ws.onmessage = (evenement) => {
        let message: MessageDirect;
        try {
          message = JSON.parse(evenement.data);
        } catch {
          return;
        }
        if (message.type === "stats") setStats(message.donnees);
        if (message.type === "noeuds") setNoeuds(message.donnees);
        ecouteurs.current.forEach((ecouteur) => ecouteur(message));
      };
      ws.onclose = () => {
        setConnecte(false);
        if (!fini) {
          minuterie = setTimeout(ouvrir, attente);
          attente = Math.min(attente * 2, 10_000);
        }
      };
    };
    ouvrir();
    return () => {
      fini = true;
      clearTimeout(minuterie);
      ws?.close();
    };
  }, []);

  return (
    <Contexte.Provider value={{ connecte, stats, noeuds, sante, simulateur, ecouter, rafraichirSimulateur }}>
      {children}
    </Contexte.Provider>
  );
}

export function useDirect() {
  const contexte = useContext(Contexte);
  if (!contexte) throw new Error("useDirect doit être utilisé dans FournisseurDirect");
  return contexte;
}

/** Appelle la fonction à chaque message du type voulu. */
export function useMessages<T extends MessageDirect["type"]>(
  type: T,
  action: (donnees: Extract<MessageDirect, { type: T }>["donnees"]) => void,
) {
  const { ecouter } = useDirect();
  const actionRef = useRef(action);
  actionRef.current = action;
  useEffect(
    () =>
      ecouter((message) => {
        if (message.type === type) actionRef.current(message.donnees as never);
      }),
    [ecouter, type],
  );
}

/** Remplace ou ajoute une alerte dans une liste triée par mise à jour, la plus récente en premier. */
export function fusionnerAlerte(liste: Alerte[], alerte: Alerte) {
  const reste = liste.filter((a) => a.alerte_id !== alerte.alerte_id);
  return [alerte, ...reste].sort((a, b) => Date.parse(b.mis_a_jour_le) - Date.parse(a.mis_a_jour_le));
}

export type { Detection, Ligne };
