// Notifications en bas à droite : nouvelle alerte rouge, nouveau bloc suspect, résultat d'une action.
import { X } from "lucide-react";
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { useMessages } from "@/lib/direct";
import { cn } from "@/lib/format";
import { diagnosticCourt } from "@/lib/libelles";

interface Notification {
  id: number;
  ton: "rouge" | "orange" | "vert" | "bleu";
  titre: string;
  texte: string;
  lien?: string;
}

const Contexte = createContext<(n: Omit<Notification, "id">) => void>(() => undefined);

export function useNotifier() {
  return useContext(Contexte);
}

const BARRES = { rouge: "bg-alerte", orange: "bg-suspect", vert: "bg-actif", bleu: "bg-accent" };

export function FournisseurNotifications({ children }: { children: ReactNode }) {
  const [liste, setListe] = useState<Notification[]>([]);
  const suivant = useRef(1);
  const connues = useRef<Set<string> | null>(null);

  const notifier = useCallback((n: Omit<Notification, "id">) => {
    const id = suivant.current++;
    setListe((l) => [...l.slice(-3), { ...n, id }]);
    setTimeout(() => setListe((l) => l.filter((x) => x.id !== id)), 8000);
  }, []);

  // Les alertes déjà là au chargement ne déclenchent pas de notification
  useEffect(() => {
    api.alertes({ limite: 500 }).then(
      (alertes) => (connues.current = new Set(alertes.map((a) => `${a.alerte_id}:${a.couleur}`))),
      () => (connues.current = new Set()),
    );
  }, []);

  useMessages("alerte", (alerte) => {
    if (!connues.current || alerte.statut === "resolue") return;
    const cle = `${alerte.alerte_id}:${alerte.couleur}`;
    if (connues.current.has(cle)) return;
    connues.current.add(cle);
    notifier({
      ton: alerte.couleur === "rouge" ? "rouge" : "orange",
      titre: alerte.couleur === "rouge" ? "Nouvelle alerte rouge" : "Bloc suspect",
      texte: `${alerte.block_id} · ${diagnosticCourt(alerte)}`,
      lien: `/alertes/${encodeURIComponent(alerte.alerte_id)}`,
    });
  });

  return (
    <Contexte.Provider value={notifier}>
      {children}
      <div className="pointer-events-none fixed right-6 bottom-6 z-50 flex w-[400px] flex-col gap-3">
        {liste.map((n) => (
          <div key={n.id} className="apparition pointer-events-auto flex gap-3 rounded-[10px] border border-bordure bg-carte px-4 py-3.5 shadow-fenetre">
            <span className={cn("w-1 shrink-0 rounded-full", BARRES[n.ton])} />
            <div className="min-w-0 flex-1">
              <div className="font-medium">{n.titre}</div>
              <div className="truncate text-xs text-texte-2">{n.texte}</div>
              {n.lien && (
                <Link to={n.lien} className="text-xs font-medium text-accent hover:underline">
                  Voir l'alerte
                </Link>
              )}
            </div>
            <button
              onClick={() => setListe((l) => l.filter((x) => x.id !== n.id))}
              className="self-start text-texte-3 hover:text-texte"
              aria-label="Fermer"
            >
              <X className="size-4" />
            </button>
          </div>
        ))}
      </div>
    </Contexte.Provider>
  );
}
