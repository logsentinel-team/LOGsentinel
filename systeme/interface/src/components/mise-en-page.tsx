// Barre latérale rétractable et en-tête de page (maquette : composants Barre latérale et écrans 1440).
import {
  Activity,
  BellRing,
  Boxes,
  ChevronRight,
  Clock,
  HeartPulse,
  LayoutDashboard,
  PanelLeftClose,
  PanelLeftOpen,
  Server,
  SlidersHorizontal,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink } from "react-router-dom";
import { useDirect } from "@/lib/direct";
import { cn } from "@/lib/format";
import { Pastille } from "./ui";

export function Logo({ replie }: { replie?: boolean }) {
  return (
    <Link to="/" className="flex items-center gap-2.5" aria-label="LogSentinel, tableau de bord">
      <img src="/logo.svg" alt="" className="size-8" />
      {!replie && (
        <span className="text-[17px] tracking-tight text-white">
          Log<span className="font-semibold">Sentinel</span>
        </span>
      )}
    </Link>
  );
}

const GROUPES: { titre: string; liens: { vers: string; libelle: string; icone: LucideIcon; compteur?: boolean }[] }[] = [
  {
    titre: "Surveillance",
    liens: [
      { vers: "/", libelle: "Tableau de bord", icone: LayoutDashboard },
      { vers: "/alertes", libelle: "Alertes", icone: BellRing, compteur: true },
      { vers: "/flux", libelle: "Flux en direct", icone: Activity },
      { vers: "/noeuds", libelle: "Nœuds du cluster", icone: Server },
    ],
  },
  {
    titre: "Système",
    liens: [
      { vers: "/sante", libelle: "Santé du système", icone: HeartPulse },
      { vers: "/modeles", libelle: "Modèles", icone: Boxes },
    ],
  },
  { titre: "Démonstration", liens: [{ vers: "/demo", libelle: "Démo et contrôle", icone: SlidersHorizontal }] },
];

function lireReplie() {
  try {
    return localStorage.getItem("logsentinel.menu_replie") === "1";
  } catch {
    return false;
  }
}

export function BarreLaterale() {
  const [replie, setReplie] = useState(lireReplie);
  const { stats, connecte, sante, simulateur } = useDirect();
  const rouges = stats?.alertes_rouges ?? 0;

  const basculer = () => {
    setReplie((r) => {
      try {
        localStorage.setItem("logsentinel.menu_replie", r ? "0" : "1");
      } catch {
        /* stockage indisponible : le choix vaut pour cette visite */
      }
      return !r;
    });
  };

  const etats = [
    {
      ok: connecte && !!simulateur?.en_marche,
      texte: !connecte ? "Direct coupé" : simulateur ? (simulateur.en_marche ? `En direct, vitesse x${simulateur.vitesse}` : "Simulateur en pause") : "Simulateur arrêté",
    },
    { ok: !!sante?.opensearch.ok, texte: sante?.opensearch.ok ? "OpenSearch connecté" : "OpenSearch injoignable" },
  ];

  return (
    <aside
      className={cn(
        "sticky top-0 flex h-screen shrink-0 flex-col bg-barre pt-5 pb-4 transition-[width] duration-200",
        replie ? "w-[72px] items-center px-3" : "w-[248px] px-4",
      )}
    >
      <div className={cn(replie ? "" : "px-2")}>
        <Logo replie={replie} />
      </div>
      <nav className="mt-7 flex flex-1 flex-col gap-1 overflow-y-auto">
        {GROUPES.map((groupe, i) => (
          <div key={groupe.titre} className={cn(i > 0 && (replie ? "mt-3 border-t border-barre-survol pt-3" : "mt-4"))}>
            {!replie && (
              <div className="mb-1.5 px-2 text-[11px] leading-[14px] font-semibold tracking-[0.06em] text-barre-discret uppercase">
                {groupe.titre}
              </div>
            )}
            {groupe.liens.map(({ vers, libelle, icone: Icone, compteur }) => (
              <NavLink
                key={vers}
                to={vers}
                end={vers === "/"}
                title={replie ? libelle : undefined}
                className={({ isActive }) =>
                  cn(
                    "relative flex h-9 items-center gap-3 rounded-lg text-sm transition-colors",
                    replie ? "w-12 justify-center" : "px-2.5",
                    isActive ? "bg-accent text-white" : "text-white/90 hover:bg-barre-survol",
                  )
                }
              >
                <Icone className="size-[18px] shrink-0" strokeWidth={1.8} />
                {!replie && <span className="flex-1 truncate">{libelle}</span>}
                {compteur && rouges > 0 && (
                  <span
                    className={cn(
                      "rounded-full bg-alerte text-[11px] leading-4 font-semibold text-white",
                      replie ? "absolute top-0.5 right-0.5 min-w-4 px-1 text-center text-[10px]" : "min-w-5 px-1.5 text-center",
                    )}
                  >
                    {replie && rouges > 9 ? "9+" : rouges}
                  </span>
                )}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      <div className={cn("mt-4 rounded-lg bg-barre-survol", replie ? "flex flex-col gap-1.5 p-2.5" : "space-y-1.5 px-3 py-2.5")}>
        {etats.map((e) => (
          <div key={e.texte} className="flex items-center gap-2 text-xs text-white" title={replie ? e.texte : undefined}>
            <span className={cn("size-2 shrink-0 rounded-full", e.ok ? "bg-actif" : "bg-suspect")} />
            {!replie && <span className="truncate">{e.texte}</span>}
          </div>
        ))}
      </div>
      <button
        onClick={basculer}
        className={cn("mt-3 flex items-center gap-2 rounded-md py-1.5 text-xs text-barre-discret hover:text-white", replie ? "px-2" : "px-2")}
        title={replie ? "Déplier le menu" : undefined}
      >
        {replie ? <PanelLeftOpen className="size-[18px]" /> : <PanelLeftClose className="size-[18px]" />}
        {!replie && "Replier le menu"}
      </button>
    </aside>
  );
}

function Horloge() {
  const [maintenant, setMaintenant] = useState(() => new Date());
  useEffect(() => {
    const t = setInterval(() => setMaintenant(new Date()), 1000);
    return () => clearInterval(t);
  }, []);
  return (
    <span className="flex items-center gap-1.5 text-sm text-texte-2 tabular-nums">
      <Clock className="size-4" />
      {maintenant.toLocaleTimeString("fr-FR", { hour12: false })}
    </span>
  );
}

export function EnTete({ titre, sousTitre, fil, actions }: {
  titre: ReactNode;
  sousTitre?: ReactNode;
  fil?: { vers: string; libelle: string }[];
  actions?: ReactNode;
}) {
  const { connecte, simulateur } = useDirect();
  return (
    <header className="sticky top-0 z-20 flex min-h-[76px] items-center gap-4 border-b border-bordure bg-carte px-8 py-3">
      <div className="min-w-0 flex-1">
        <h1 className="truncate text-2xl leading-8 font-semibold">{titre}</h1>
        {fil ? (
          <nav className="flex items-center gap-1 text-xs text-texte-2">
            {fil.map((f, i) => (
              <span key={f.vers} className="flex items-center gap-1">
                {i > 0 && <ChevronRight className="size-3" />}
                <Link to={f.vers} className="hover:text-accent">
                  {f.libelle}
                </Link>
              </span>
            ))}
          </nav>
        ) : (
          sousTitre && <p className="text-xs text-texte-2">{sousTitre}</p>
        )}
      </div>
      <div className="flex items-center gap-2">
        <Pastille ton={connecte ? "vert" : "orange"}>
          <span className={connecte ? "" : "clignote"}>{connecte ? "En direct" : "Reconnexion…"}</span>
        </Pastille>
        <Pastille ton="neutre">
          {simulateur ? (simulateur.en_marche ? `Vitesse x${simulateur.vitesse}` : "En pause") : "Simulateur arrêté"}
        </Pastille>
      </div>
      <Horloge />
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </header>
  );
}

export function Contenu({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn("mx-auto w-full max-w-[1400px] space-y-5 px-8 py-6", className)}>{children}</div>;
}
