// UI-05 : Alertes, une par bloc à problème, mises à jour en direct.
import { CheckCircle2, Search } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { FenetreInjection } from "@/components/injection";
import { Contenu, EnTete } from "@/components/mise-en-page";
import { Carte, Pastille, Squelette, Vide } from "@/components/ui";
import { api } from "@/lib/api";
import { fusionnerAlerte, useDirect, useMessages } from "@/lib/direct";
import { cn, heure, nombre, pourcent } from "@/lib/format";
import { aUnDiagnostic, diagnosticCourt, etatAlerte, STATUTS } from "@/lib/libelles";
import { TYPES_PANNE, type Alerte } from "@/lib/types";

type Filtre = "toutes" | "rouges" | "suspectes" | "resolues";

const FILTRES: Record<Filtre, { statut: string; couleur?: string }> = {
  toutes: { statut: "ouverte,vue" },
  rouges: { statut: "ouverte,vue", couleur: "rouge" },
  suspectes: { statut: "ouverte,vue", couleur: "orange" },
  resolues: { statut: "resolue" },
};

function correspond(a: Alerte, filtre: Filtre, type: string) {
  const f = FILTRES[filtre];
  if (!f.statut.split(",").includes(a.statut)) return false;
  if (f.couleur && a.couleur !== f.couleur) return false;
  if (type && a.diagnostic?.type !== type) return false;
  return true;
}

export default function Alertes() {
  const { stats } = useDirect();
  const [parametres, setParametres] = useSearchParams();
  const filtre = (parametres.get("filtre") as Filtre) || "toutes";
  const type = parametres.get("type") ?? "";
  const [recherche, setRecherche] = useState("");
  const [alertes, setAlertes] = useState<Alerte[] | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const naviguer = useNavigate();

  useEffect(() => {
    setAlertes(null);
    api
      .alertes({ ...FILTRES[filtre], type: type || undefined, limite: 200 })
      .then((a) => {
        setAlertes(a);
        setErreur(null);
      })
      .catch((e) => setErreur(e.message));
  }, [filtre, type]);

  useMessages("alerte", (alerte) =>
    setAlertes((liste) => {
      if (!liste) return liste;
      const sans = liste.filter((a) => a.alerte_id !== alerte.alerte_id);
      return correspond(alerte, filtre, type) ? fusionnerAlerte(sans, alerte) : sans;
    }),
  );

  const visibles = useMemo(
    () => (alertes ?? []).filter((a) => !recherche || a.block_id.includes(recherche.trim())),
    [alertes, recherche],
  );

  const changer = (cle: string, valeur: string) => {
    const p = new URLSearchParams(parametres);
    if (valeur) p.set(cle, valeur);
    else p.delete(cle);
    setParametres(p, { replace: true });
  };

  const onglets: { cle: Filtre; libelle: string; nombre?: number; ton: "bleu" | "rouge" | "orange" | "neutre" }[] = [
    { cle: "toutes", libelle: "Toutes", nombre: stats ? stats.alertes_rouges + stats.alertes_orange : undefined, ton: "bleu" },
    { cle: "rouges", libelle: "Rouges", nombre: stats?.alertes_rouges, ton: "rouge" },
    { cle: "suspectes", libelle: "Suspectes", nombre: stats?.alertes_orange, ton: "orange" },
    { cle: "resolues", libelle: "Résolues", nombre: stats?.alertes_resolues, ton: "neutre" },
  ];

  return (
    <>
      <EnTete titre="Alertes" sousTitre="Une alerte par bloc à problème, mise à jour en direct" actions={<FenetreInjection />} />
      <Contenu>
        <div className="flex flex-wrap items-center gap-2">
          {onglets.map((o) => (
            <button
              key={o.cle}
              onClick={() => changer("filtre", o.cle === "toutes" ? "" : o.cle)}
              className={cn("rounded-full transition-shadow", filtre === o.cle ? "ring-2 ring-accent/30" : "opacity-80 hover:opacity-100")}
            >
              <Pastille ton={filtre === o.cle ? o.ton : "neutre"}>
                {o.libelle}
                {o.nombre !== undefined && ` · ${nombre(o.nombre)}`}
              </Pastille>
            </button>
          ))}
          <div className="ml-auto flex items-center gap-2">
            <select
              value={type}
              onChange={(e) => changer("type", e.target.value)}
              className="h-9 rounded-lg border border-bordure bg-carte px-3 text-sm focus:outline-2 focus:outline-accent"
              aria-label="Type de panne"
            >
              <option value="">Tous les types de panne</option>
              {TYPES_PANNE.map((t) => (
                <option key={t}>{t}</option>
              ))}
            </select>
            <label className="flex h-9 w-[280px] items-center gap-2 rounded-lg border border-bordure bg-carte px-3 focus-within:outline-2 focus-within:outline-accent">
              <Search className="size-4 text-texte-3" />
              <input
                value={recherche}
                onChange={(e) => setRecherche(e.target.value)}
                placeholder="Chercher un bloc (blk_...)"
                className="w-full bg-transparent text-sm outline-none placeholder:text-texte-3"
              />
            </label>
          </div>
        </div>

        <Carte corps="p-0" className="overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-discret text-left text-[11px] font-semibold tracking-[0.06em] text-texte-2 uppercase">
                <th className="w-10 py-3 pl-4" />
                <th className="py-3 pr-4">Bloc</th>
                <th className="py-3 pr-4">Diagnostic</th>
                <th className="py-3 pr-4">Confiance</th>
                <th className="py-3 pr-4">Détections</th>
                <th className="py-3 pr-4">Mise à jour</th>
                <th className="py-3 pr-4">Statut</th>
                <th className="py-3 pr-4">État</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-bordure">
              {erreur ? (
                <tr>
                  <td colSpan={8} className="p-6 text-center text-alerte-texte">
                    Impossible de lire les alertes : {erreur}
                  </td>
                </tr>
              ) : alertes === null ? (
                [0, 1, 2, 3, 4].map((i) => (
                  <tr key={i}>
                    <td colSpan={8} className="px-4 py-3">
                      <Squelette className="h-6 w-full" />
                    </td>
                  </tr>
                ))
              ) : visibles.length === 0 ? (
                <tr>
                  <td colSpan={8}>
                    <Vide
                      icone={CheckCircle2}
                      titre={filtre === "resolues" ? "Aucune alerte résolue" : "Aucune alerte"}
                      texte={
                        recherche
                          ? "Aucun bloc ne correspond à cette recherche."
                          : filtre === "resolues"
                            ? "Les alertes marquées comme résolues apparaîtront ici."
                            : "Le cluster se comporte normalement pour ce filtre."
                      }
                    />
                  </td>
                </tr>
              ) : (
                visibles.map((a) => {
                  const etat = etatAlerte(a);
                  return (
                    <tr
                      key={a.alerte_id}
                      onClick={() => naviguer(`/alertes/${encodeURIComponent(a.alerte_id)}`)}
                      className="apparition cursor-pointer hover:bg-discret"
                    >
                      <td className="py-3 pl-4">
                        <span className={cn("block h-5 w-[3px] rounded-full", a.couleur === "rouge" ? "bg-alerte" : "bg-suspect")} />
                      </td>
                      <td className="py-3 pr-4 font-medium">{a.block_id}</td>
                      <td className={cn("py-3 pr-4", aUnDiagnostic(a) ? "" : "text-texte-2")}>{diagnosticCourt(a)}</td>
                      <td className="py-3 pr-4 tabular-nums">{aUnDiagnostic(a) ? pourcent(a.diagnostic.confiance) : "·"}</td>
                      <td className="py-3 pr-4 tabular-nums">{a.nb_detections}</td>
                      <td className="py-3 pr-4 text-xs text-texte-3 tabular-nums">{heure(a.mis_a_jour_le)}</td>
                      <td className="py-3 pr-4 text-texte-2">{STATUTS[a.statut] ?? a.statut}</td>
                      <td className="py-3 pr-4">
                        <Pastille ton={etat.ton}>{etat.libelle}</Pastille>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </Carte>
        {alertes && alertes.length >= 200 && <p className="text-xs text-texte-3">Les 200 alertes les plus récentes sont affichées.</p>}
      </Contenu>
    </>
  );
}
