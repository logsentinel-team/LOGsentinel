// UI-07 : Démo et contrôle, pour piloter le simulateur pendant la démonstration (routes /demo relayées par l'API).
import { Clock, Info, Pause, Play, Power, RotateCcw, Server, Zap } from "lucide-react";
import { useState } from "react";
import { trierNoeuds } from "@/components/cartes";
import { ChoixTypePanne, Compteur, injecter } from "@/components/injection";
import { Contenu, EnTete } from "@/components/mise-en-page";
import { useNotifier } from "@/components/notifications";
import { Bandeau, Bouton, Carte, Etiquette, Fenetre, Pastille, Segmente } from "@/components/ui";
import { api, ErreurApi } from "@/lib/api";
import { useDirect } from "@/lib/direct";
import { cn, heure } from "@/lib/format";
import { noter, useJournal } from "@/lib/journal";
import { etatNoeud } from "@/lib/libelles";

const VITESSES = [1, 10, 100];

function texteVitesse(v: number) {
  if (v === 1) return "x1 : le cluster avance à son rythme réel.";
  const secondes = Math.round(60 / v);
  return `x${v} : une minute du cluster passe en ${secondes} seconde${secondes > 1 ? "s" : ""}. Le découpage en sessions ne change pas.${
    v >= 100 ? " À cette vitesse, la détection peut prendre quelques secondes de retard sur un PC portable." : ""
  }`;
}

export default function Demo() {
  const { simulateur, noeuds, rafraichirSimulateur } = useDirect();
  const notifier = useNotifier();
  const journal = useJournal();
  const [envoi, setEnvoi] = useState<string | null>(null);
  const [typePanne, setTypePanne] = useState("Proc_killDN");
  const [nombreBlocs, setNombreBlocs] = useState(3);
  const [aArreter, setAArreter] = useState<string | null>(null);

  const absent = !simulateur;
  const datanodes = trierNoeuds(noeuds ?? []).filter((n) => n.role === "datanode");

  async function agir(cle: string, appel: () => Promise<unknown>, texte: string) {
    setEnvoi(cle);
    try {
      await appel();
      noter(texte);
      rafraichirSimulateur();
    } catch (e) {
      const message = e instanceof ErreurApi ? e.message : "Erreur inconnue";
      noter(`${texte} : refusé (${message})`, false);
      notifier({ ton: "rouge", titre: "Commande refusée", texte: message });
    }
    setEnvoi(null);
  }

  const arreter = async () => {
    if (!aArreter) return;
    await agir("arret", () => api.demo.arreterNoeud(aArreter), `${aArreter} arrêté`);
    setAArreter(null);
  };

  return (
    <>
      <EnTete titre="Démo et contrôle" sousTitre="Piloter le simulateur pendant la démonstration" />
      <Contenu>
        {absent ? (
          <Bandeau
            icone={Info}
            ton="orange"
            titre="Simulateur injoignable"
            texte="Les commandes sont désactivées. Lancer le simulateur : docker compose --profile a_venir up -d simulateur"
          />
        ) : (
          <Bandeau icone={Info} ton="bleu" texte="Le simulateur rejoue les vraies lignes de test de HDFS.log et les traces de TraceBench. Rien n'est inventé." />
        )}

        <div className="grid grid-cols-2 items-start gap-4">
          <Carte
            titre="Lecture des données"
            droite={
              simulateur && (
                <Pastille ton={simulateur.en_marche ? "vert" : "neutre"}>
                  {simulateur.en_marche ? "En cours" : "En pause"}
                  {simulateur.heure_cluster ? ` · cluster à ${heure(simulateur.heure_cluster)}` : ""}
                </Pastille>
              )
            }
          >
            <div className="space-y-5">
              <div className="flex gap-2">
                {simulateur?.en_marche ? (
                  <Bouton icone={Pause} disabled={absent} chargement={envoi === "pause"} onClick={() => agir("pause", () => api.demo.action("pause"), "Lecture mise en pause")}>
                    Pause
                  </Bouton>
                ) : (
                  <Bouton variante="principal" icone={Play} disabled={absent} chargement={envoi === "demarrer"} onClick={() => agir("demarrer", () => api.demo.action("demarrer"), "Lecture démarrée")}>
                    Démarrer
                  </Bouton>
                )}
                <Bouton icone={RotateCcw} disabled={absent} chargement={envoi === "reinitialiser"} onClick={() => agir("reinitialiser", () => api.demo.action("reinitialiser"), "Simulateur remis à zéro")}>
                  Remettre à zéro
                </Bouton>
              </div>

              <div className="space-y-2">
                <div className="font-medium">Vitesse</div>
                <p className="text-xs text-texte-2">{texteVitesse(simulateur?.vitesse ?? 10)}</p>
                <Segmente
                  options={VITESSES.map((v) => ({ valeur: v, libelle: `x${v}` }))}
                  valeur={simulateur?.vitesse ?? null}
                  desactive={absent || envoi !== null}
                  changer={(v) => agir("vitesse", () => api.demo.vitesse(v), `Vitesse passée à x${v}`)}
                />
              </div>

              <div className="space-y-2">
                <div className="font-medium">Nombre de DataNodes</div>
                <p className="text-xs text-texte-2">Les adresses IP réelles sont réparties sur les nœuds simulés, toujours de la même façon.</p>
                <Compteur
                  valeur={simulateur?.nb_datanodes ?? 3}
                  min={1}
                  max={20}
                  desactive={absent || envoi !== null}
                  changer={(n) => agir("noeuds", () => api.demo.noeuds(n), `Nombre de DataNodes passé à ${n}`)}
                />
              </div>

              <div className="flex items-center gap-2 rounded-lg bg-discret px-3 py-2.5 text-xs text-texte-2">
                <Clock className="size-4 shrink-0" />
                Fin de session : 60 s de silence pour le bloc (fixé à l'entraînement, non modifiable).
              </div>
            </div>
          </Carte>

          <div className="space-y-4">
            <Carte titre="Injecter des anomalies">
              <p className="text-xs text-texte-2">Envoie tout de suite de vrais blocs anormaux du test, avec leur trace.</p>
              <div className="mt-4 grid grid-cols-[1fr_auto_auto] items-end gap-3">
                <div className="space-y-2">
                  <Etiquette>Type de panne</Etiquette>
                  <ChoixTypePanne compact valeur={typePanne} changer={setTypePanne} />
                </div>
                <div className="space-y-2">
                  <Etiquette>Nombre de blocs</Etiquette>
                  <Compteur valeur={nombreBlocs} changer={setNombreBlocs} min={1} max={50} />
                </div>
                <Bouton
                  variante="principal"
                  icone={Zap}
                  disabled={absent}
                  chargement={envoi === "injecter"}
                  onClick={async () => {
                    setEnvoi("injecter");
                    await injecter(typePanne, nombreBlocs, notifier);
                    setEnvoi(null);
                  }}
                >
                  Injecter
                </Bouton>
              </div>
            </Carte>

            <Carte titre="Arrêter un DataNode">
              <p className="text-xs text-texte-2">Le nœud devient silencieux et une panne du type qui correspond est injectée.</p>
              <ul className="mt-3 divide-y divide-bordure border-t border-bordure">
                {datanodes.length === 0 && <li className="py-3 text-xs text-texte-3">Aucun DataNode connu pour l'instant.</li>}
                {datanodes.map((n) => {
                  const etat = etatNoeud(n.etat);
                  return (
                    <li key={n.noeud_id} className="flex items-center gap-3 py-3">
                      <Server className="size-[18px] text-texte-2" strokeWidth={1.8} />
                      <div className="flex-1">
                        <div className="font-medium">{n.noeud_id}</div>
                        <div className="text-xs text-texte-3">{n.ip ?? "adresse inconnue"}</div>
                      </div>
                      <Pastille ton={etat.ton}>{etat.libelle}</Pastille>
                      <Bouton variante="danger" petit icone={Power} disabled={absent || n.etat === "arrete"} onClick={() => setAArreter(n.noeud_id)}>
                        Arrêter
                      </Bouton>
                    </li>
                  );
                })}
              </ul>
            </Carte>
          </div>
        </div>

        <Carte titre="Journal des actions" droite="depuis ce navigateur">
          {journal.length === 0 ? (
            <p className="text-xs text-texte-3">Aucune action pour l'instant.</p>
          ) : (
            <ul className="space-y-1.5 font-mono text-xs">
              {journal.map((e, i) => (
                <li key={i} className={cn("flex gap-4", !e.ok && "text-alerte-texte")}>
                  <span className="text-texte-3">{heure(e.moment)}</span>
                  <span>{e.texte}</span>
                </li>
              ))}
            </ul>
          )}
        </Carte>
      </Contenu>

      <Fenetre
        ouverte={aArreter !== null}
        changer={(o) => !o && setAArreter(null)}
        titre={`Arrêter ${aArreter ?? ""} ?`}
        sousTitre="Le nœud cesse d'envoyer des logs. Les blocs en cours sur ce nœud vont échouer et devraient produire des alertes."
        icone={Power}
        ton="rouge"
        largeur={460}
        pied={
          <>
            <Bouton onClick={() => setAArreter(null)}>Annuler</Bouton>
            <Bouton variante="danger" icone={Power} chargement={envoi === "arret"} onClick={arreter}>
              Arrêter le nœud
            </Bouton>
          </>
        }
      >
        <div className="rounded-lg bg-discret px-3 py-2.5 text-xs text-texte-2">
          Le nœud passe à « Silencieux » dans Nœuds du cluster après 30 s sans ligne.
        </div>
      </Fenetre>
    </>
  );
}
