// UI-06 : Détail d'une alerte, avec son diagnostic, ses explications, sa trace et ses lignes de log.
import { CheckCheck, Eye, FileText, Loader2, RotateCcw, SearchX, Workflow } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Contenu, EnTete } from "@/components/mise-en-page";
import { useNotifier } from "@/components/notifications";
import { Bouton, Carte, Pastille, Squelette, Vide } from "@/components/ui";
import { api, ErreurApi } from "@/lib/api";
import { useMessages } from "@/lib/direct";
import { cn, decimal, duree, ecartSecondes, heure, pourcent, score } from "@/lib/format";
import { niveauConfiance, raisonDetection, SOURCES, STATUTS, TONS_SOURCE } from "@/lib/libelles";
import type { Alerte, Ligne, Raison, StatutAlerte, TraceLiee } from "@/lib/types";

const POINTS: Record<string, string> = { rouge: "bg-alerte", orange: "bg-suspect", violet: "bg-diagnostic", bleu: "bg-accent", neutre: "bg-neutre", vert: "bg-actif" };

function premierePhrase(texte?: string) {
  if (!texte) return "";
  const fin = texte.indexOf(". ");
  return fin > 0 ? texte.slice(0, fin + 1) : texte;
}

function CarteDiagnostic({ alerte }: { alerte: Alerte }) {
  const d = alerte.diagnostic;
  const entete = `${d?.modele === "xgboost_v3" ? "XGBoost v3" : d?.modele ?? ""}${alerte.trace_id ? ` · trace ${alerte.trace_id}` : ""}`;

  if (alerte.couleur === "orange") {
    return (
      <Carte titre="Diagnostic" droite={<Pastille ton="orange">À confirmer</Pastille>}>
        <p className="text-texte-2">
          Bloc suspect : seul DeepLog l'a signalé. Le diagnostic du type de panne se fait quand les règles ou le One-Class SVM
          confirment l'anomalie.
        </p>
      </Carte>
    );
  }
  if (!d || d.statut === "en_attente") {
    return (
      <Carte titre="Diagnostic" droite={<Pastille ton="bleu">En attente</Pastille>}>
        <div className="flex items-center gap-2.5 text-texte-2">
          <Loader2 className="size-[18px] animate-spin text-accent" />
          {alerte.trace_id ? "Le coordinateur attend la trace liée au bloc pour lancer le diagnostic." : "Diagnostic en cours."}
        </div>
        <p className="mt-2 text-xs text-texte-3">La page se met à jour toute seule dès que le diagnostic arrive.</p>
      </Carte>
    );
  }
  const sansDiagnostic: Record<string, string> = {
    trace_introuvable: "Aucune trace n'a été reçue pour ce bloc après 10 essais. L'alerte reste valable, mais sans diagnostic du type de panne.",
    sans_trace: "Les lignes de ce bloc ne portent aucun trace_id : le diagnostic du type de panne est impossible. L'alerte reste valable.",
    trace_incomplete: "La trace liée a été reçue mais n'est pas terminée : le diagnostic du type de panne n'est pas lancé sur une trace incomplète. L'alerte reste valable.",
    erreur_modele: "Le modèle de diagnostic a échoué sur cette trace. L'alerte reste valable ; relancer le cœur si l'erreur se répète.",
  };
  if (sansDiagnostic[d.statut]) {
    const libelles: Record<string, string> = { trace_introuvable: "Trace introuvable", trace_incomplete: "Trace incomplète", sans_trace: "Sans trace", erreur_modele: "Erreur du modèle" };
    const libelle = libelles[d.statut];
    return (
      <Carte titre="Diagnostic" droite={<Pastille ton="neutre">{libelle}</Pastille>}>
        <p className="text-texte-2">{sansDiagnostic[d.statut]}</p>
      </Carte>
    );
  }

  const confiance = niveauConfiance(d.confiance);
  const incertain = d.statut === "incertain";
  return (
    <Carte titre="Diagnostic" droite={entete}>
      <div className="flex items-start justify-between gap-4">
        <div>
          <div className="text-[28px] leading-9 font-semibold">{d.type}</div>
          <div className="text-texte-2">{premierePhrase(alerte.explication?.fiche?.sens)}</div>
        </div>
        <div className="text-right">
          <Pastille ton={incertain ? "orange" : confiance.ton}>{incertain ? "Incertain" : confiance.libelle}</Pastille>
          <div className={cn("mt-1 text-xl font-semibold tabular-nums", incertain ? "text-suspect-texte" : "text-actif-texte")}>{pourcent(d.confiance)}</div>
        </div>
      </div>
      <div className="mt-3 h-2 rounded-full bg-discret">
        <div className={cn("h-full rounded-full", incertain ? "bg-suspect" : "bg-actif")} style={{ width: `${(d.confiance ?? 0) * 100}%` }} />
      </div>
      {d.second_type && (
        <>
          {incertain && (
            <div className="mt-2 h-2 rounded-full bg-discret">
              <div className="h-full rounded-full bg-suspect/60" style={{ width: `${(d.second_confiance ?? 0) * 100}%` }} />
            </div>
          )}
          <p className="mt-3 text-xs text-texte-2">
            2e choix : {d.second_type}, {pourcent(d.second_confiance)}
            {incertain ? " : trop proche du premier, vérifier à la main avant de conclure." : ""}
          </p>
        </>
      )}
    </Carte>
  );
}

function BarreShap({ raison, max }: { raison: Raison; max: number }) {
  const positive = raison.contribution >= 0;
  const largeur = `${Math.max(3, (Math.abs(raison.contribution) / max) * 100)}%`;
  return (
    <div className="grid grid-cols-[1fr_240px_64px] items-center gap-4 py-2">
      <div className="min-w-0">
        <div className="first-letter:uppercase">{raison.phrase}</div>
        <div className="font-mono text-xs text-texte-3">{raison.colonne}</div>
      </div>
      <div className="grid grid-cols-2">
        <div className="flex justify-end">{!positive && <div className="h-2 rounded-l-sm bg-alerte" style={{ width: largeur }} />}</div>
        <div>{positive && <div className="h-2 rounded-r-sm bg-accent" style={{ width: largeur }} />}</div>
      </div>
      <div className={cn("text-right tabular-nums", positive ? "text-accent" : "text-alerte-texte")}>
        {positive ? "+" : "−"}
        {decimal(Math.abs(raison.contribution), 2)}
      </div>
    </div>
  );
}

function CarteTrace({ alerte, trace }: { alerte: Alerte; trace: TraceLiee | null }) {
  const lignes: [string, string][] = [];
  let message = "";
  if (!alerte.trace_id) message = "Les lignes de ce bloc ne portent aucun trace_id.";
  else if (!trace) message = "";
  else if (!trace.trace && trace.spans.length === 0)
    message = alerte.diagnostic?.statut === "trace_introuvable" ? "Trace jamais reçue après 10 essais." : "Trace pas encore reçue.";
  if (alerte.trace_id) lignes.push(["trace_id", alerte.trace_id]);
  if (trace && (trace.trace || trace.spans.length)) {
    const spans = trace.spans;
    const echecs = spans.filter((s) => s.erreur).length;
    const t = trace.trace;
    lignes.push(["Opération", t?.titre ?? spans[0]?.titre_trace ?? spans[0]?.operation ?? "·"]);
    lignes.push(["Étapes", `${t?.nb_spans ?? spans.length}${echecs ? `, dont ${echecs} en échec` : ", aucune en échec"}`]);
    const debut = t?.debut ?? spans[0]?.debut;
    const fin = t?.fin ?? spans[0]?.fin;
    lignes.push(["Durée", debut && fin ? `${duree(ecartSecondes(debut, fin))}${t?.statut === "complete" ? ", complète" : ""}` : "·"]);
  }
  return (
    <Carte titre={<span className="flex items-center gap-2"><Workflow className="size-4 text-texte-2" />Trace liée</span>}>
      {trace === null && alerte.trace_id ? (
        <Squelette className="h-20 w-full" />
      ) : (
        <>
          <dl className="space-y-2.5 text-xs">
            {lignes.map(([k, v]) => (
              <div key={k} className="flex justify-between gap-3">
                <dt className="text-texte-2">{k}</dt>
                <dd className={cn("text-right font-medium", k === "trace_id" && "font-mono")}>{v}</dd>
              </div>
            ))}
          </dl>
          {message && <p className={cn("text-xs text-texte-2", lignes.length && "mt-3")}>{message}</p>}
        </>
      )}
    </Carte>
  );
}

export default function DetailAlerte() {
  const { id = "" } = useParams();
  const [alerte, setAlerte] = useState<Alerte | null>(null);
  const [introuvable, setIntrouvable] = useState(false);
  const [lignes, setLignes] = useState<Ligne[] | null>(null);
  const [trace, setTrace] = useState<TraceLiee | null>(null);
  const [envoi, setEnvoi] = useState<StatutAlerte | null>(null);
  const notifier = useNotifier();

  const lireAnnexes = useCallback(() => {
    api.logsAlerte(id).then(setLignes, () => setLignes([]));
    api.traceAlerte(id).then(setTrace, () => setTrace({ trace_id: null, trace: null, spans: [] }));
  }, [id]);

  useEffect(() => {
    setAlerte(null);
    setLignes(null);
    setTrace(null);
    setIntrouvable(false);
    api.alerte(id).then(setAlerte, (e) => e instanceof ErreurApi && e.statut === 404 && setIntrouvable(true));
    lireAnnexes();
  }, [id, lireAnnexes]);

  useMessages("alerte", (a) => {
    if (a.alerte_id !== id) return;
    setAlerte(a);
    lireAnnexes();
  });

  const changerStatut = async (statut: StatutAlerte) => {
    setEnvoi(statut);
    try {
      setAlerte(await api.changerStatut(id, statut));
    } catch (e) {
      notifier({ ton: "rouge", titre: "Statut non changé", texte: e instanceof Error ? e.message : "Erreur inconnue" });
    }
    setEnvoi(null);
  };

  if (introuvable) {
    return (
      <>
        <EnTete titre="Alerte introuvable" fil={[{ vers: "/alertes", libelle: "Alertes" }, { vers: `/alertes/${id}`, libelle: "Détail d'une alerte" }]} />
        <Contenu>
          <Carte>
            <Vide icone={SearchX} ton="neutre" titre="Cette alerte n'existe pas" texte={`Aucune alerte pour ${id}. Les index ont peut-être été recréés.`} action={<Link to="/alertes" className="text-sm font-medium text-accent hover:underline">Revenir aux alertes</Link>} />
          </Carte>
        </Contenu>
      </>
    );
  }

  const actions = alerte && (
    <>
      {alerte.statut === "ouverte" && (
        <Bouton icone={Eye} chargement={envoi === "vue"} onClick={() => changerStatut("vue")}>
          Marquer comme vue
        </Bouton>
      )}
      {alerte.statut !== "resolue" ? (
        <Bouton variante="principal" icone={CheckCheck} chargement={envoi === "resolue"} onClick={() => changerStatut("resolue")}>
          Résoudre
        </Bouton>
      ) : (
        <Bouton icone={RotateCcw} chargement={envoi === "ouverte"} onClick={() => changerStatut("ouverte")}>
          Rouvrir
        </Bouton>
      )}
    </>
  );

  const explication = alerte?.explication;
  const raisons = explication?.raisons_diagnostic ?? [];
  const hesitation = explication?.hesitation ?? [];
  const maxShap = Math.max(0.01, ...[...raisons, ...hesitation].map((r) => Math.abs(r.contribution)));
  const historique = [...(alerte?.historique ?? [])].sort((a, b) => Date.parse(a.horodatage) - Date.parse(b.horodatage));
  const noeudsLignes = [...new Set((lignes ?? []).map((l) => l.noeud_id))].sort();
  const marquees = (lignes ?? []).filter((l) => l.detection).length;

  return (
    <>
      <EnTete
        titre={alerte?.block_id ?? id}
        fil={[{ vers: "/alertes", libelle: "Alertes" }, { vers: `/alertes/${id}`, libelle: "Détail d'une alerte" }]}
        actions={actions}
      />
      <Contenu>
        {!alerte ? (
          <div className="grid grid-cols-[1fr_320px] gap-4">
            <Squelette className="h-[480px]" />
            <Squelette className="h-[480px]" />
          </div>
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-2 text-xs text-texte-2">
              <Pastille ton={alerte.couleur === "rouge" ? "rouge" : "orange"}>{alerte.couleur === "rouge" ? "Alerte rouge" : "Bloc suspect"}</Pastille>
              <Pastille ton="neutre">{STATUTS[alerte.statut]}</Pastille>
              <span>
                Créée à {heure(alerte.cree_le)} · mise à jour à {heure(alerte.mis_a_jour_le)} · {alerte.nb_detections} détection
                {alerte.nb_detections > 1 ? "s" : ""}
                {alerte.derniere_detection?.session_numero ? ` · session ${alerte.derniere_detection.session_numero} du bloc` : ""}
              </span>
            </div>

            <div className="grid grid-cols-[1fr_320px] items-start gap-4">
              <div className="space-y-4">
                <CarteDiagnostic alerte={alerte} />

                {raisons.length > 0 && (
                  <Carte titre="Pourquoi ce type" droite={`contributions SHAP vers ${alerte.diagnostic.type}`} corps="px-5 pt-2 pb-5">
                    <div className="divide-y divide-transparent">
                      {[...raisons, ...hesitation].map((r) => (
                        <BarreShap key={r.colonne + r.contribution} raison={r} max={maxShap} />
                      ))}
                    </div>
                    <p className="mt-2 text-xs text-texte-2">
                      En bleu : ce qui pousse vers ce type. En rouge : ce qui fait hésiter
                      {alerte.diagnostic.second_type ? ` (proche de ${alerte.diagnostic.second_type})` : ""}.
                    </p>
                  </Carte>
                )}

                {explication?.fiche ? (
                  <section className="rounded-xl bg-accent-doux p-5">
                    <h2 className="text-[15px] font-semibold">Ce que ça veut dire</h2>
                    <p className="mt-3">{explication.fiche.sens}</p>
                    <h3 className="mt-4 font-semibold">À vérifier</h3>
                    <p className="mt-2">{explication.fiche.verifier}</p>
                  </section>
                ) : (
                  explication?.texte && (
                    <section className="rounded-xl bg-accent-doux p-5">
                      <h2 className="text-[15px] font-semibold">Explication</h2>
                      <p className="mt-3">{explication.texte}</p>
                      {explication.etat === "en_attente" && <p className="mt-2 text-xs text-texte-2">Explication du diagnostic en attente.</p>}
                    </section>
                  )
                )}
              </div>

              <div className="space-y-4">
                <Carte titre="Historique des détections">
                  <ol className="space-y-4">
                    {historique.map((h, i) => {
                      const ton = h.source === "diagnostic" ? "violet" : TONS_SOURCE[h.source] ?? (h.couleur === "orange" ? "orange" : "rouge");
                      return (
                        <li key={i} className="flex gap-3">
                          <span className={cn("mt-1.5 size-2 shrink-0 rounded-full", POINTS[ton])} />
                          <div className="min-w-0">
                            <div className="text-xs text-texte-3 tabular-nums">{heure(h.horodatage)}</div>
                            <div className="font-medium">{SOURCES[h.source] ?? h.source}</div>
                            <div className="text-xs text-texte-2">{h.resume}</div>
                          </div>
                        </li>
                      );
                    })}
                  </ol>
                  {alerte.derniere_detection?.score !== null && alerte.derniere_detection?.score !== undefined && (
                    <p className="mt-4 border-t border-bordure pt-3 text-xs text-texte-2">
                      Dernier score {SOURCES[alerte.derniere_detection.source] ?? alerte.derniere_detection.source} :{" "}
                      {score(alerte.derniere_detection.score)} pour un seuil de {score(alerte.derniere_detection.seuil)}
                    </p>
                  )}
                </Carte>

                {(explication?.raisons_detection?.length ?? 0) > 0 && (
                  <Carte titre="Pourquoi le bloc est anormal">
                    <ul className="space-y-3">
                      {explication!.raisons_detection.map((r, i) => {
                        const t = raisonDetection(r);
                        return (
                          <li key={i}>
                            <div className="font-medium">{t.titre}</div>
                            <div className="text-xs text-texte-2">{t.detail}</div>
                          </li>
                        );
                      })}
                    </ul>
                  </Carte>
                )}

                <CarteTrace alerte={alerte} trace={trace} />
              </div>
            </div>

            <Carte
              titre={<span className="flex items-center gap-2"><FileText className="size-4 text-texte-2" />Lignes de log du bloc</span>}
              droite={lignes ? `${lignes.length} ligne${lignes.length > 1 ? "s" : ""}${marquees ? `, ${marquees} signalée${marquees > 1 ? "s" : ""}` : ""} · ${noeudsLignes.join(", ")}` : ""}
            >
              {lignes === null ? (
                <Squelette className="h-24 w-full" />
              ) : lignes.length === 0 ? (
                <p className="text-xs text-texte-2">Aucune ligne de ce bloc dans l'index logs.</p>
              ) : (
                <div className="max-h-[360px] overflow-y-auto rounded-lg bg-discret py-2 font-mono text-xs leading-5">
                  {lignes.map((l, i) => (
                    <div
                      key={i}
                      className={cn(
                        "flex items-center gap-3 px-3 py-0.5 whitespace-nowrap",
                        l.detection && (l.detection.couleur === "rouge" ? "bg-alerte-fond text-alerte-texte" : "bg-suspect-fond text-suspect-texte"),
                      )}
                    >
                      <span className="w-[62px] shrink-0 text-texte-3">{heure(l.horodatage)}</span>
                      <span className="w-[92px] shrink-0 text-texte-2">{l.noeud_id}</span>
                      <span className={cn("w-10 shrink-0", l.niveau === "WARN" ? "text-suspect-texte" : "text-texte-2")}>{l.niveau}</span>
                      <span className="w-8 shrink-0 text-accent">{l.evenement}</span>
                      <span className="min-w-0 flex-1 truncate" title={`${l.composant}: ${l.message}`}>
                        {l.composant}: {l.message}
                      </span>
                      {l.detection && (
                        <Pastille ton={l.detection.couleur === "rouge" ? "rouge" : "orange"} className="shrink-0 font-sans">
                          {l.detection.resume}
                        </Pastille>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </Carte>

            {trace && trace.spans.length > 0 && (
              <Carte titre="Étapes de la trace" droite={`${trace.spans.length} spans`} corps="px-5 pt-3 pb-4">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left text-[11px] font-semibold tracking-[0.06em] text-texte-2 uppercase">
                      <th className="py-2">Opération</th>
                      <th className="py-2">Machine</th>
                      <th className="py-2">Début</th>
                      <th className="py-2 text-right">Durée</th>
                      <th className="py-2 pl-6">Erreur</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-bordure">
                    {trace.spans.map((s) => (
                      <tr key={s.span_id} className={s.erreur ? "bg-alerte-fond text-alerte-texte" : ""}>
                        <td className={cn("py-1.5", s.parent_id && "pl-4")}>{s.operation}</td>
                        <td className="py-1.5">{s.machine}</td>
                        <td className="py-1.5 tabular-nums">{heure(s.debut)}</td>
                        <td className="py-1.5 text-right tabular-nums">{s.duree_ms === null ? "en cours" : duree(s.duree_ms / 1000)}</td>
                        <td className="py-1.5 pl-6">{s.erreur ?? ""}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Carte>
            )}
          </>
        )}
      </Contenu>
    </>
  );
}
