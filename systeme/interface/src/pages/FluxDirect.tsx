// Flux en direct : les lignes telles que l'adaptateur les reçoit, avec les détections surlignées.
import { Pause, Play, Search } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Contenu, EnTete } from "@/components/mise-en-page";
import { Bouton, Pastille, Squelette } from "@/components/ui";
import { api } from "@/lib/api";
import { useDirect, useMessages } from "@/lib/direct";
import { cn, heure, parSeconde } from "@/lib/format";
import type { Ligne } from "@/lib/types";

const MAX_LIGNES = 200;
type Niveau = "" | "INFO" | "WARN";

export default function FluxDirect() {
  const { stats, noeuds, connecte } = useDirect();
  const [lignes, setLignes] = useState<Ligne[] | null>(null);
  const [enPause, setEnPause] = useState(false);
  const [noeud, setNoeud] = useState("");
  const [niveau, setNiveau] = useState<Niveau>("");
  const [detectionsSeules, setDetectionsSeules] = useState(false);
  const [recherche, setRecherche] = useState("");

  useEffect(() => {
    setLignes(null);
    api
      .logs({ noeud: noeud || undefined, niveau: niveau || undefined, detections: detectionsSeules, limite: 100 })
      .then(setLignes, () => setLignes([]));
  }, [noeud, niveau, detectionsSeules]);

  useMessages("lignes", (nouvelles) => {
    if (enPause) return;
    const gardees = nouvelles.filter(
      (l) => (!noeud || l.noeud_id === noeud) && (!niveau || l.niveau === niveau) && (!detectionsSeules || l.detection),
    );
    if (gardees.length) setLignes((liste) => [...gardees, ...(liste ?? [])].slice(0, MAX_LIGNES));
  });

  const visibles = useMemo(() => {
    const r = recherche.trim().toLowerCase();
    if (!r) return lignes ?? [];
    return (lignes ?? []).filter(
      (l) => l.message.toLowerCase().includes(r) || l.noeud_id.includes(r) || (l.evenement ?? "").toLowerCase() === r,
    );
  }, [lignes, recherche]);

  const noms = (noeuds ?? []).map((n) => n.noeud_id).sort();

  return (
    <>
      <EnTete
        titre="Flux en direct"
        sousTitre="Les lignes de log telles que l'adaptateur les reçoit, avec les détections surlignées"
        actions={
          <Bouton icone={enPause ? Play : Pause} onClick={() => setEnPause((p) => !p)}>
            {enPause ? "Reprendre le défilement" : "Mettre en pause le défilement"}
          </Bouton>
        }
      />
      <Contenu>
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex h-9 w-[320px] items-center gap-2 rounded-lg border border-bordure bg-carte px-3 focus-within:outline-2 focus-within:outline-accent">
            <Search className="size-4 text-texte-3" />
            <input
              value={recherche}
              onChange={(e) => setRecherche(e.target.value)}
              placeholder="Filtrer par bloc, nœud ou événement (E7)"
              className="w-full bg-transparent text-sm outline-none placeholder:text-texte-3"
            />
          </label>
          <select
            value={noeud}
            onChange={(e) => setNoeud(e.target.value)}
            className="h-9 rounded-lg border border-bordure bg-carte px-3 text-sm"
            aria-label="Nœud"
          >
            <option value="">Tous les nœuds</option>
            {noms.map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
          {(["", "INFO", "WARN"] as Niveau[]).map((n) => (
            <button key={n} onClick={() => setNiveau(n)}>
              <Pastille ton={niveau === n ? (n === "WARN" ? "orange" : "bleu") : "neutre"}>{n || "Tous niveaux"}</Pastille>
            </button>
          ))}
          <button onClick={() => setDetectionsSeules((d) => !d)}>
            <Pastille ton={detectionsSeules ? "rouge" : "neutre"}>Seulement les détections</Pastille>
          </button>
        </div>

        <section className="overflow-hidden rounded-xl border border-bordure bg-carte shadow-carte">
          <div className="flex items-center gap-2 bg-discret px-5 py-2.5 text-xs font-medium text-texte-2">
            <span className={cn("size-2 rounded-full", connecte && !enPause ? "clignote bg-actif" : "bg-neutre")} />
            {enPause ? "Défilement en pause" : connecte ? "Réception en direct" : "Direct coupé, reconnexion…"} ·{" "}
            {parSeconde(stats?.lignes_par_seconde)} lignes/s · {visibles.length} ligne{visibles.length > 1 ? "s" : ""} affichée
            {visibles.length > 1 ? "s" : ""}
            <span className="ml-auto text-texte-3">échantillon des lignes reçues, les plus récentes en haut</span>
          </div>
          {lignes === null ? (
            <div className="space-y-2 p-4">
              {[0, 1, 2, 3, 4, 5].map((i) => (
                <Squelette key={i} className="h-5 w-full" />
              ))}
            </div>
          ) : visibles.length === 0 ? (
            <p className="p-8 text-center text-texte-2">Aucune ligne pour ce filtre. Le simulateur est-il lancé ?</p>
          ) : (
            <div className="max-h-[calc(100vh-250px)] divide-y divide-bordure overflow-auto font-mono text-xs leading-5">
              {visibles.map((l, i) => (
                <div
                  key={`${l.ingere_le}-${i}`}
                  className={cn(
                    "flex items-center gap-4 px-5 py-1.5 whitespace-nowrap",
                    l.detection && (l.detection.couleur === "rouge" ? "bg-alerte-fond" : "bg-suspect-fond"),
                  )}
                >
                  <span className="w-[70px] shrink-0 text-texte-3">{heure(l.horodatage)}</span>
                  <span className="w-[100px] shrink-0 text-texte-2">{l.noeud_id}</span>
                  <span className={cn("w-11 shrink-0", l.niveau === "WARN" ? "text-suspect-texte" : "text-texte-2")}>{l.niveau}</span>
                  <span className="w-9 shrink-0 text-accent">{l.evenement ?? "?"}</span>
                  <span
                    className={cn(
                      "min-w-0 flex-1 truncate",
                      l.detection ? (l.detection.couleur === "rouge" ? "text-alerte-texte" : "text-suspect-texte") : "text-texte",
                    )}
                    title={l.message}
                  >
                    {l.message}
                  </span>
                  {l.detection && l.block_ids[0] && (
                    <Link to={`/alertes/${encodeURIComponent(l.block_ids[0])}`} className="shrink-0 font-sans">
                      <Pastille ton={l.detection.couleur === "rouge" ? "rouge" : "orange"}>{l.detection.resume}</Pastille>
                    </Link>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>
      </Contenu>
    </>
  );
}
