// Cartes KPI et cartes nœud (maquette : page Composants).
import { Server, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cn, heure, nombre, parSeconde } from "@/lib/format";
import { etatNoeud } from "@/lib/libelles";
import type { Noeud } from "@/lib/types";
import { Courbe, Pastille, Squelette } from "./ui";

const ACCENTS = {
  neutre: "text-texte",
  rouge: "text-alerte",
  orange: "text-suspect",
  vert: "text-actif",
};

export function CarteKpi({ icone: Icone, intitule, valeur, detail, accent = "neutre" }: {
  icone: LucideIcon;
  intitule: string;
  valeur: ReactNode;
  detail: string;
  accent?: keyof typeof ACCENTS;
}) {
  return (
    <div className="rounded-xl border border-bordure bg-carte px-[18px] py-4 shadow-carte">
      <div className="flex items-center gap-2 text-xs font-medium text-texte">
        <Icone className="size-4 text-texte-2" strokeWidth={1.8} />
        {intitule}
      </div>
      <div className={cn("mt-1.5 text-[28px] leading-[34px] font-semibold tabular-nums", ACCENTS[accent])}>
        {valeur ?? <Squelette className="h-8 w-16" />}
      </div>
      <div className="mt-1.5 text-xs text-texte-3">{detail}</div>
    </div>
  );
}

const COULEURS_COURBE = { vert: "#16a34a", orange: "#d97706", neutre: "#94a3b8" };

export function CarteNoeud({ noeud }: { noeud: Noeud }) {
  const etat = etatNoeud(noeud.etat);
  const ton = etat.ton === "vert" ? "vert" : etat.ton === "orange" ? "orange" : "neutre";
  const detail =
    noeud.etat === "actif"
      ? `${nombre(noeud.nb_lignes)} lignes · ${parSeconde(noeud.lignes_par_seconde)} lignes/s`
      : `Dernière ligne à ${heure(noeud.derniere_ligne_le)} · ${nombre(noeud.nb_lignes)} lignes`;
  return (
    <div className="rounded-xl border border-bordure bg-carte p-4 shadow-carte">
      <div className="flex items-center gap-2">
        <Server className="size-[18px] text-texte-2" strokeWidth={1.8} />
        <span className="flex-1 truncate font-medium">{noeud.noeud_id}</span>
        <Pastille ton={etat.ton}>{etat.libelle}</Pastille>
      </div>
      <div className="mt-3">
        <Courbe valeurs={noeud.activite} couleur={COULEURS_COURBE[ton]} />
      </div>
      <div className="mt-2 text-xs text-texte-2">{detail}</div>
      <div className="mt-0.5 text-xs text-texte-3">{noeud.ip ?? (noeud.role === "namenode" ? "NameNode" : "DataNode")}</div>
    </div>
  );
}

/** Le NameNode d'abord, puis les DataNodes dans l'ordre. */
export function trierNoeuds(noeuds: Noeud[]) {
  return [...noeuds].sort((a, b) => (a.role === b.role ? a.noeud_id.localeCompare(b.noeud_id) : a.role === "namenode" ? -1 : 1));
}
