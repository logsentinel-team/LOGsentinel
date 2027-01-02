// UI-04 : Tableau de bord, vue d'ensemble en direct.
import { Activity, BellRing, CheckCircle2, Layers, Server, TriangleAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CarteKpi, CarteNoeud, trierNoeuds } from "@/components/cartes";
import { FenetreInjection } from "@/components/injection";
import { Contenu, EnTete } from "@/components/mise-en-page";
import { Carte, INFOBULLE, Pastille, Squelette, Vide } from "@/components/ui";
import { api } from "@/lib/api";
import { fusionnerAlerte, useDirect, useMessages } from "@/lib/direct";
import { heure, nombre, parSeconde, pourcent } from "@/lib/format";
import { aUnDiagnostic, diagnosticCourt, etatAlerte } from "@/lib/libelles";
import type { Alerte } from "@/lib/types";

const COULEURS = { ocsvm: "#2563c9", regles: "#dc2626", deeplog: "#d97706" };
const AXE = { fontSize: 11, fill: "#94a3b8" };

function Legende({ elements }: { elements: { couleur: string; libelle: string }[] }) {
  return (
    <div className="mt-3 flex flex-wrap gap-4 text-xs text-texte-2">
      {elements.map((e) => (
        <span key={e.libelle} className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-[2px]" style={{ background: e.couleur }} />
          {e.libelle}
        </span>
      ))}
    </div>
  );
}

function infoBulle(valeur: unknown, nom: unknown) {
  return [nombre(Number(valeur)), String(nom)] as [string, string];
}

export default function TableauDeBord() {
  const { stats, noeuds } = useDirect();
  const [alertes, setAlertes] = useState<Alerte[] | null>(null);

  useEffect(() => {
    api.alertes({ statut: "ouverte,vue", limite: 5 }).then(setAlertes, () => setAlertes([]));
  }, []);

  useMessages("alerte", (alerte) =>
    setAlertes((liste) => {
      const sans = (liste ?? []).filter((a) => a.alerte_id !== alerte.alerte_id);
      return alerte.statut === "resolue" ? sans : fusionnerAlerte(sans, alerte).slice(0, 5);
    }),
  );

  const datanodes = stats?.datanodes_total ?? 0;
  const debit = (stats?.debit ?? []).map((d) => ({ ...d, heure: heure(d.t).slice(0, 5) }));
  const detections = (stats?.detections_par_minute ?? []).map((d) => ({ ...d, heure: heure(d.t).slice(0, 5) }));
  const maxType = Math.max(1, ...(stats?.types_panne ?? []).map((t) => t.nombre));

  return (
    <>
      <EnTete titre="Tableau de bord" sousTitre="Vue d'ensemble du cluster HDFS surveillé en temps réel" actions={<FenetreInjection />} />
      <Contenu>
        <div className="grid grid-cols-5 gap-4">
          <CarteKpi icone={BellRing} intitule="Alertes rouges ouvertes" valeur={stats && nombre(stats.alertes_rouges)} detail="règles ou One-Class SVM" accent="rouge" />
          <CarteKpi icone={TriangleAlert} intitule="Blocs suspects" valeur={stats && nombre(stats.alertes_orange)} detail="signalés par DeepLog seul" accent="orange" />
          <CarteKpi icone={Activity} intitule="Lignes par seconde" valeur={stats && parSeconde(stats.lignes_par_seconde)} detail="moyenne sur 1 min" />
          <CarteKpi
            icone={Server}
            intitule="Nœuds actifs"
            valeur={stats && `${stats.noeuds_actifs} / ${stats.noeuds_total}`}
            detail={`namenode et ${datanodes} DataNode${datanodes > 1 ? "s" : ""}`}
            accent={stats && stats.noeuds_actifs < stats.noeuds_total ? "orange" : "vert"}
          />
          <CarteKpi icone={Layers} intitule="Sessions notées" valeur={stats && nombre(stats.sessions_notees)} detail="depuis le lancement" />
        </div>

        <div className="grid grid-cols-[1fr_320px] gap-4">
          <Carte titre="Débit des logs en direct" droite="lignes par seconde, 10 dernières minutes">
            <div className="h-[170px]">
              {stats ? (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={debit} margin={{ top: 8, right: 16, left: -20, bottom: 0 }}>
                    <CartesianGrid stroke="#e2e8f0" strokeDasharray="4 4" vertical={false} />
                    <XAxis dataKey="heure" tick={AXE} tickLine={false} axisLine={{ stroke: "#e2e8f0" }} interval="preserveStartEnd" minTickGap={40} />
                    <YAxis tick={AXE} tickLine={false} axisLine={false} allowDecimals={false} />
                    <Tooltip {...INFOBULLE} formatter={(v) => [parSeconde(Number(v)), "lignes par seconde"]} labelFormatter={(l) => `${l}`} />
                    <Line type="monotone" dataKey="lignes_par_seconde" stroke="#2563c9" strokeWidth={2} dot={false} isAnimationActive={false} />
                  </LineChart>
                </ResponsiveContainer>
              ) : (
                <Squelette className="h-full w-full" />
              )}
            </div>
            <Legende elements={[{ couleur: "#2563c9", libelle: "lignes par seconde reçues par l'adaptateur" }]} />
          </Carte>

          <Carte titre="Détections par minute" droite="minutes du cluster">
            <div className="h-[170px]">
              {stats && detections.length === 0 ? (
                <div className="flex h-full items-center justify-center text-xs text-texte-3">Aucune détection pour l'instant</div>
              ) : stats ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={detections} margin={{ top: 8, right: 8, left: -28, bottom: 0 }}>
                    <XAxis dataKey="heure" tick={AXE} tickLine={false} axisLine={{ stroke: "#e2e8f0" }} interval="preserveStartEnd" minTickGap={24} />
                    <YAxis tick={AXE} tickLine={false} axisLine={false} allowDecimals={false} />
                    <Tooltip {...INFOBULLE} formatter={infoBulle} />
                    <Bar dataKey="deeplog" name="DeepLog" stackId="d" fill={COULEURS.deeplog} isAnimationActive={false} />
                    <Bar dataKey="regles" name="Règles" stackId="d" fill={COULEURS.regles} isAnimationActive={false} />
                    <Bar dataKey="ocsvm" name="One-Class SVM" stackId="d" fill={COULEURS.ocsvm} radius={[2, 2, 0, 0]} isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <Squelette className="h-full w-full" />
              )}
            </div>
            <Legende
              elements={[
                { couleur: COULEURS.deeplog, libelle: "DeepLog" },
                { couleur: COULEURS.regles, libelle: "Règles" },
                { couleur: COULEURS.ocsvm, libelle: "One-Class SVM" },
              ]}
            />
          </Carte>
        </div>

        <div className="grid grid-cols-[1fr_320px] gap-4">
          <Carte
            titre="Dernières alertes"
            droite={
              <Link to="/alertes" className="text-sm font-medium text-accent hover:underline">
                Tout voir
              </Link>
            }
            corps="px-5 pt-3 pb-2"
          >
            {alertes === null ? (
              <div className="space-y-3 py-2">
                {[0, 1, 2].map((i) => (
                  <Squelette key={i} className="h-10 w-full" />
                ))}
              </div>
            ) : alertes.length === 0 ? (
              <Vide icone={CheckCircle2} titre="Aucune alerte ouverte" texte="Le cluster se comporte normalement. Les alertes apparaîtront ici dès qu'un bloc sera jugé anormal." />
            ) : (
              <ul className="divide-y divide-bordure">
                {alertes.map((a) => {
                  const etat = etatAlerte(a);
                  return (
                    <li key={a.alerte_id}>
                      <Link to={`/alertes/${encodeURIComponent(a.alerte_id)}`} className="-mx-2 flex items-center gap-3 rounded-lg px-2 py-3 hover:bg-discret">
                        <span className={`h-9 w-[3px] rounded-full ${a.couleur === "rouge" ? "bg-alerte" : "bg-suspect"}`} />
                        <div className="min-w-0 flex-1">
                          <div className="truncate font-medium">{a.block_id}</div>
                          <div className="text-xs text-texte-2">
                            {diagnosticCourt(a)}
                            {aUnDiagnostic(a) && ` · confiance ${pourcent(a.diagnostic.confiance)}`}
                          </div>
                        </div>
                        <span className="text-xs text-texte-3 tabular-nums">{heure(a.mis_a_jour_le)}</span>
                        <Pastille ton={etat.ton}>{etat.libelle}</Pastille>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            )}
          </Carte>

          <Carte titre="Types de panne diagnostiqués" corps="px-5 pt-4 pb-5">
            {stats && stats.types_panne.length === 0 ? (
              <p className="py-6 text-center text-xs text-texte-3">Aucun diagnostic pour l'instant</p>
            ) : (
              <ul className="space-y-3.5">
                {(stats?.types_panne ?? []).slice(0, 6).map((t) => (
                  <li key={t.type}>
                    <div className="flex justify-between text-xs font-medium">
                      <span>{t.type}</span>
                      <span className="text-texte-2 tabular-nums">{t.nombre}</span>
                    </div>
                    <div className="mt-1.5 h-1.5 rounded-full bg-discret">
                      <div className="h-full rounded-full bg-diagnostic" style={{ width: `${(t.nombre / maxType) * 100}%` }} />
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Carte>
        </div>

        <div className="grid grid-cols-4 gap-4">
          {noeuds === null
            ? [0, 1, 2, 3].map((i) => <Squelette key={i} className="h-[124px]" />)
            : trierNoeuds(noeuds).slice(0, 8).map((n) => <CarteNoeud key={n.noeud_id} noeud={n} />)}
        </div>
      </Contenu>
    </>
  );
}
