// Composants de base de la maquette (page Composants du Figma) : boutons, pastilles, cartes, fenêtres, états vides.
import * as Dialog from "@radix-ui/react-dialog";
import { Loader2, X, type LucideIcon } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { cn } from "@/lib/format";
import type { Ton } from "@/lib/libelles";

type StyleBouton = "principal" | "secondaire" | "fantome" | "danger";

const STYLES_BOUTON: Record<StyleBouton, string> = {
  principal: "bg-accent text-white hover:bg-accent-fonce shadow-carte",
  secondaire: "bg-carte text-texte border border-bordure hover:bg-discret shadow-carte",
  fantome: "text-accent hover:bg-accent-doux",
  danger: "bg-alerte text-white hover:bg-red-700 shadow-carte",
};

export function Bouton({
  variante = "secondaire",
  icone: Icone,
  chargement,
  petit,
  className,
  children,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variante?: StyleBouton;
  icone?: LucideIcon;
  chargement?: boolean;
  petit?: boolean;
}) {
  return (
    <button
      {...props}
      disabled={props.disabled || chargement}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-lg font-medium whitespace-nowrap transition-colors",
        "disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent",
        petit ? "h-8 px-3 text-[13px]" : "h-9 px-4 text-sm",
        STYLES_BOUTON[variante],
        className,
      )}
    >
      {chargement ? <Loader2 className="size-4 animate-spin" /> : Icone && <Icone className="size-4" strokeWidth={2} />}
      {children}
    </button>
  );
}

const TONS: Record<Ton, { fond: string; texte: string; point: string }> = {
  rouge: { fond: "bg-alerte-fond", texte: "text-alerte-texte", point: "bg-alerte" },
  orange: { fond: "bg-suspect-fond", texte: "text-suspect-texte", point: "bg-suspect" },
  vert: { fond: "bg-actif-fond", texte: "text-actif-texte", point: "bg-actif" },
  neutre: { fond: "bg-neutre-fond", texte: "text-neutre-texte", point: "bg-neutre" },
  bleu: { fond: "bg-accent-doux", texte: "text-accent", point: "bg-accent" },
  violet: { fond: "bg-diagnostic-fond", texte: "text-diagnostic", point: "bg-diagnostic" },
};

export function Pastille({ ton, children, point = true, className }: { ton: Ton; children: ReactNode; point?: boolean; className?: string }) {
  const t = TONS[ton];
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap", t.fond, t.texte, className)}>
      {point && <span className={cn("size-1.5 rounded-full", t.point)} />}
      {children}
    </span>
  );
}

export function couleurTon(ton: Ton) {
  return TONS[ton].point;
}

export function Carte({ titre, droite, children, className, corps = "p-5" }: {
  titre?: ReactNode;
  droite?: ReactNode;
  children: ReactNode;
  className?: string;
  corps?: string;
}) {
  return (
    <section className={cn("rounded-xl border border-bordure bg-carte shadow-carte", className)}>
      {titre && (
        <header className="flex items-center justify-between gap-3 px-5 pt-[18px]">
          <h2 className="text-[15px] leading-[22px] font-semibold">{titre}</h2>
          {droite && <div className="text-xs text-texte-3">{droite}</div>}
        </header>
      )}
      <div className={corps}>{children}</div>
    </section>
  );
}

export function Etiquette({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn("text-[11px] leading-[14px] font-semibold tracking-[0.06em] uppercase text-texte-2", className)}>{children}</div>;
}

export function Segmente<T extends string | number>({ options, valeur, changer, desactive }: {
  options: { valeur: T; libelle: string }[];
  valeur: T | null;
  changer: (v: T) => void;
  desactive?: boolean;
}) {
  return (
    <div className="inline-flex rounded-lg bg-discret p-1">
      {options.map((o) => (
        <button
          key={String(o.valeur)}
          disabled={desactive}
          onClick={() => changer(o.valeur)}
          className={cn(
            "h-8 min-w-14 rounded-md px-3 text-sm font-medium transition-colors disabled:opacity-50",
            o.valeur === valeur ? "bg-carte text-texte shadow-carte" : "text-texte-2 hover:text-texte",
          )}
        >
          {o.libelle}
        </button>
      ))}
    </div>
  );
}

export function Squelette({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-md bg-discret", className)} />;
}

export function Vide({ icone: Icone, titre, texte, action, ton = "vert" }: {
  icone: LucideIcon;
  titre: string;
  texte: string;
  action?: ReactNode;
  ton?: Ton;
}) {
  return (
    <div className="flex flex-col items-center gap-3 px-6 py-10 text-center">
      <div className={cn("flex size-12 items-center justify-center rounded-full", TONS[ton].fond)}>
        <Icone className={cn("size-[22px]", TONS[ton].texte)} />
      </div>
      <div className="text-[15px] font-semibold">{titre}</div>
      <p className="max-w-[320px] text-texte-2">{texte}</p>
      {action}
    </div>
  );
}

export function Bandeau({ icone: Icone, ton, titre, texte, action }: {
  icone: LucideIcon;
  ton: "rouge" | "bleu" | "orange";
  titre?: string;
  texte: ReactNode;
  action?: ReactNode;
}) {
  const styles = {
    rouge: "bg-alerte-fond border-alerte/40 text-alerte-texte",
    bleu: "bg-accent-doux border-transparent text-accent",
    orange: "bg-suspect-fond border-suspect/40 text-suspect-texte",
  }[ton];
  return (
    <div className={cn("flex items-center gap-3 rounded-xl border px-4 py-3", styles)}>
      <Icone className="size-5 shrink-0" />
      <div className="flex-1">
        {titre && <div className="font-medium">{titre}</div>}
        <div className={titre ? "text-xs" : ""}>{texte}</div>
      </div>
      {action}
    </div>
  );
}

export function Fenetre({ ouverte, changer, titre, sousTitre, icone: Icone, ton = "bleu", children, pied, largeur = 560 }: {
  ouverte: boolean;
  changer: (ouverte: boolean) => void;
  titre: string;
  sousTitre?: string;
  icone?: LucideIcon;
  ton?: "bleu" | "rouge";
  children: ReactNode;
  pied: ReactNode;
  largeur?: number;
}) {
  return (
    <Dialog.Root open={ouverte} onOpenChange={changer}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-slate-950/45" />
        <Dialog.Content
          style={{ width: largeur }}
          className="apparition fixed top-1/2 left-1/2 z-50 max-w-[calc(100vw-32px)] -translate-x-1/2 -translate-y-1/2 rounded-xl border border-bordure bg-carte p-6 shadow-fenetre focus:outline-none"
        >
          <div className="flex items-start gap-3">
            {Icone && (
              <div className={cn("flex size-9 shrink-0 items-center justify-center rounded-lg", ton === "rouge" ? "bg-alerte-fond text-alerte-texte" : "bg-accent-doux text-accent")}>
                <Icone className="size-[18px]" />
              </div>
            )}
            <div className="flex-1">
              <Dialog.Title className="text-lg leading-6 font-semibold">{titre}</Dialog.Title>
              {sousTitre && <Dialog.Description className="mt-1 text-texte-2">{sousTitre}</Dialog.Description>}
            </div>
            <Dialog.Close className="rounded-md p-1 text-texte-3 hover:bg-discret hover:text-texte" aria-label="Fermer">
              <X className="size-[18px]" />
            </Dialog.Close>
          </div>
          <div className="mt-5 space-y-4">{children}</div>
          <div className="mt-6 flex justify-end gap-2">{pied}</div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

/** Petite courbe d'activité (cartes nœud). */
export function Courbe({ valeurs, couleur, hauteur = 28 }: { valeurs: number[]; couleur: string; hauteur?: number }) {
  if (!valeurs.length) return <div style={{ height: hauteur }} />;
  const max = Math.max(...valeurs, 0.001);
  const largeur = 200;
  const pas = valeurs.length > 1 ? largeur / (valeurs.length - 1) : largeur;
  const points = valeurs.map((v, i) => `${(i * pas).toFixed(1)},${(hauteur - 2 - (v / max) * (hauteur - 4)).toFixed(1)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${largeur} ${hauteur}`} preserveAspectRatio="none" className="w-full" style={{ height: hauteur }}>
      <polyline points={points} fill="none" stroke={couleur} strokeWidth="2" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
    </svg>
  );
}

/** Réglages communs des infobulles des graphiques : pas d'animation (elle partait du coin du graphique
 *  et faisait apparaître une barre de défilement), et l'infobulle reste dans le graphique. */
export const INFOBULLE = {
  isAnimationActive: false,
  allowEscapeViewBox: { x: false, y: false },
  wrapperStyle: { outline: "none", zIndex: 10 },
} as const;
