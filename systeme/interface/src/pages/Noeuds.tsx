// Nœuds du cluster : le NameNode et les DataNodes simulés, avec leur activité en direct.
import { Plus } from "lucide-react";
import { useState } from "react";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CarteNoeud, trierNoeuds } from "@/components/cartes";
import { Contenu, EnTete } from "@/components/mise-en-page";
import { useNotifier } from "@/components/notifications";
import { Bouton, Carte, INFOBULLE, Pastille, Squelette } from "@/components/ui";
import { api, ErreurApi } from "@/lib/api";
import { useDirect } from "@/lib/direct";
import { decimal, parSeconde } from "@/lib/format";
import { noter } from "@/lib/journal";

const COULEURS = ["#1b2f4b", "#2563c9", "#16a34a", "#d97706", "#7c3aed", "#0891b2", "#db2777", "#65a30d"];

export default function Noeuds() {
  const { noeuds, simulateur, rafraichirSimulateur } = useDirect();
  const notifier = useNotifier();
  const [envoi, setEnvoi] = useState(false);
  const liste = trierNoeuds(noeuds ?? []);
  const compte = (etat: string) => liste.filter((n) => n.etat === etat).length;

  // Une ligne par tranche de 30 s, une colonne par nœud
  const tranches = Math.max(0, ...liste.map((n) => n.activite.length));
  const donnees = Array.from({ length: tranches }, (_, i) => {
    const point: Record<string, number | string> = { t: decimal(((tranches - 1 - i) * 30) / 60, 1).replace(",0", "") };
    for (const n of liste) point[n.noeud_id] = n.activite[i] ?? 0;
    return point;
  });

  const ajouter = async () => {
    if (!simulateur) return;
    setEnvoi(true);
    const nombre = simulateur.nb_datanodes + 1;
    try {
      await api.demo.noeuds(nombre);
      noter(`Nombre de DataNodes passé à ${nombre}`);
      rafraichirSimulateur();
    } catch (e) {
      notifier({ ton: "rouge", titre: "DataNode non ajouté", texte: e instanceof ErreurApi ? e.message : "Erreur inconnue" });
    }
    setEnvoi(false);
  };

  return (
    <>
      <EnTete
        titre="Nœuds du cluster"
        sousTitre="Le NameNode et les DataNodes simulés, avec leur activité en direct"
        actions={
          <Bouton icone={Plus} disabled={!simulateur} chargement={envoi} onClick={ajouter} title={simulateur ? undefined : "Simulateur injoignable"}>
            Ajouter un DataNode
          </Bouton>
        }
      />
      <Contenu>
        <div className="flex gap-2">
          <Pastille ton="vert">{compte("actif")} actif{compte("actif") > 1 ? "s" : ""}</Pastille>
          <Pastille ton="orange">{compte("silencieux")} silencieux</Pastille>
          <Pastille ton="neutre">{compte("arrete")} arrêté{compte("arrete") > 1 ? "s" : ""}</Pastille>
        </div>

        <div className="grid grid-cols-4 gap-4">
          {noeuds === null
            ? [0, 1, 2, 3].map((i) => <Squelette key={i} className="h-[124px]" />)
            : liste.map((n) => <CarteNoeud key={n.noeud_id} noeud={n} />)}
          {simulateur && (
            <button
              onClick={ajouter}
              disabled={envoi}
              className="flex min-h-[124px] flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-neutre text-texte-2 hover:border-accent hover:text-accent"
            >
              <Plus className="size-5" />
              <span className="font-medium">Ajouter un DataNode</span>
            </button>
          )}
        </div>

        <Carte titre="Lignes par seconde, par nœud" droite="10 dernières minutes, heure d'arrivée">
          <div className="h-[220px]">
            {noeuds === null ? (
              <Squelette className="h-full w-full" />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={donnees} margin={{ top: 12, right: 16, left: -20, bottom: 0 }}>
                  <XAxis dataKey="t" tick={<GraduationTemps />} tickLine={false} axisLine={{ stroke: "#e2e8f0" }} interval={3} />
                  <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} />
                  <Tooltip {...INFOBULLE} formatter={(v, nom) => [`${parSeconde(Number(v))} lignes/s`, String(nom)]} labelFormatter={(t) => (t === "0" ? "maintenant" : `il y a ${t} min`)} />
                  {liste.map((n, i) => (
                    <Line key={n.noeud_id} dataKey={n.noeud_id} stroke={COULEURS[i % COULEURS.length]} strokeWidth={2} dot={false} isAnimationActive={false} />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            )}
          </div>
          <div className="mt-3 flex flex-wrap gap-4 text-xs text-texte-2">
            {liste.map((n, i) => (
              <span key={n.noeud_id} className="flex items-center gap-1.5">
                <span className="size-2.5 rounded-[2px]" style={{ background: COULEURS[i % COULEURS.length] }} />
                {n.noeud_id}
                {n.etat !== "actif" ? ` (${n.etat})` : ""}
              </span>
            ))}
          </div>
        </Carte>
      </Contenu>
    </>
  );
}

/** Graduation de l'axe du temps : le premier libellé est calé à gauche et « maintenant » à droite,
 *  pour qu'aucun ne soit coupé par le bord du graphique. */
function GraduationTemps(props: { x?: number; y?: number; index?: number; visibleTicksCount?: number; payload?: { value: string } }) {
  const { x = 0, y = 0, index = 0, visibleTicksCount = 0, payload } = props;
  const valeur = payload?.value ?? "";
  const dernier = index === visibleTicksCount - 1 || valeur === "0";
  const ancre = index === 0 ? "start" : dernier ? "end" : "middle";
  return (
    <text x={x} y={y + 12} textAnchor={ancre} fontSize={11} fill="#94a3b8">
      {valeur === "0" ? "maintenant" : `-${valeur} min`}
    </text>
  );
}
