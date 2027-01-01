// Santé du système : état de chaque composant et nombre de documents à chaque étape du chemin des données.
import { Database, FileText, Gauge, Radio, RefreshCw, Send, Server, type LucideIcon } from "lucide-react";
import { useEffect, useState } from "react";
import { Contenu, EnTete } from "@/components/mise-en-page";
import { Bandeau, Bouton, Carte, Pastille, Squelette } from "@/components/ui";
import { api } from "@/lib/api";
import { useDirect } from "@/lib/direct";
import { dateHeure, duree, nombre } from "@/lib/format";
import type { Ton } from "@/lib/libelles";
import type { Sante as TypeSante } from "@/lib/types";

function Composant({ icone: Icone, nom, ton, etat, ligne1, ligne2 }: {
  icone: LucideIcon;
  nom: string;
  ton: Ton;
  etat: string;
  ligne1: string;
  ligne2: string;
}) {
  return (
    <div className="space-y-2.5 rounded-xl border border-bordure bg-carte p-5 shadow-carte">
      <div className="flex items-center gap-2 font-medium">
        <Icone className="size-[18px] text-texte-2" strokeWidth={1.8} />
        {nom}
      </div>
      <Pastille ton={ton}>{etat}</Pastille>
      <div className="text-xs font-medium">{ligne1}</div>
      <div className="text-xs text-texte-3">{ligne2}</div>
    </div>
  );
}

const ETAPES: { cle: keyof NonNullable<TypeSante["chemin"]>; libelle: string; couleur: string }[] = [
  { cle: "lignes", libelle: "Lignes lues", couleur: "bg-barre" },
  { cle: "sessions", libelle: "Sessions notées", couleur: "bg-accent" },
  { cle: "detections", libelle: "Détections", couleur: "bg-suspect" },
  { cle: "alertes", libelle: "Alertes", couleur: "bg-alerte" },
  { cle: "diagnostics", libelle: "Diagnostics", couleur: "bg-diagnostic" },
];

export default function Sante() {
  const { sante: santeDirect, connecte, simulateur } = useDirect();
  const [sante, setSante] = useState<TypeSante | null>(santeDirect);
  const [lecture, setLecture] = useState(false);

  const relire = () => {
    setLecture(true);
    api.sante().then(setSante, () => setSante(null)).finally(() => setLecture(false));
  };
  useEffect(() => {
    if (santeDirect) setSante(santeDirect);
  }, [santeDirect]);
  useEffect(relire, []);

  const adaptateur = sante?.adaptateur;
  const recent = adaptateur?.il_y_a_s !== null && adaptateur?.il_y_a_s !== undefined && adaptateur.il_y_a_s < 30;
  const chemin = sante?.chemin;
  const max = Math.max(1, ...(chemin ? ETAPES.map((e) => chemin[e.cle]) : [1]));

  return (
    <>
      <EnTete
        titre="Santé du système"
        sousTitre="État de chaque composant et du chemin des données"
        actions={
          <Bouton icone={RefreshCw} chargement={lecture} onClick={relire}>
            Relire
          </Bouton>
        }
      />
      <Contenu>
        {sante && !sante.opensearch.ok && (
          <Bandeau icone={Database} ton="rouge" titre="Connexion à OpenSearch perdue" texte="Les chiffres affichés ne sont plus à jour. L'API réessaie toute seule ; vérifier docker compose ps." />
        )}
        {!sante && !lecture && (
          <Bandeau icone={Server} ton="rouge" titre="API injoignable" texte="Impossible de lire l'état du système. Vérifier que le service api tourne (docker compose ps)." />
        )}

        <div className="grid grid-cols-5 gap-4">
          {!sante ? (
            [0, 1, 2, 3, 4].map((i) => <Squelette key={i} className="h-[136px]" />)
          ) : (
            <>
              <Composant
                icone={Radio}
                nom="Simulateur"
                ton={sante.simulateur.ok ? (simulateur?.en_marche ? "vert" : "neutre") : "orange"}
                etat={sante.simulateur.ok ? (simulateur?.en_marche ? "En marche" : "En pause") : "Injoignable"}
                ligne1={simulateur ? `x${simulateur.vitesse}, ${simulateur.nb_datanodes} DataNodes` : "aucune réponse sur /demo/etat"}
                ligne2="port 8100"
              />
              <Composant
                icone={FileText}
                nom="Adaptateur et cœur"
                ton={recent ? "vert" : adaptateur?.derniere_ligne_le ? "orange" : "neutre"}
                etat={recent ? "Reçoit des lignes" : adaptateur?.derniere_ligne_le ? "Aucune ligne récente" : "Aucune ligne"}
                ligne1={adaptateur?.derniere_ligne_le ? `dernière ligne il y a ${duree(adaptateur.il_y_a_s)}` : "aucune ligne dans l'index logs"}
                ligne2={adaptateur?.derniere_ligne_le ? dateHeure(adaptateur.derniere_ligne_le) : "lancer le simulateur"}
              />
              <Composant
                icone={Send}
                nom="Collecteur de spans"
                ton={sante.collecteur.ok ? "vert" : "orange"}
                etat={sante.collecteur.ok ? "En marche" : "Injoignable"}
                ligne1={sante.collecteur.ok ? "POST /spans prêt" : "aucune réponse sur /sante"}
                ligne2="port 8200"
              />
              <Composant
                icone={Database}
                nom="OpenSearch"
                ton={sante.opensearch.ok ? "vert" : "rouge"}
                etat={sante.opensearch.ok ? "Connecté" : "Injoignable"}
                ligne1={sante.opensearch.statut ? `cluster ${sante.opensearch.statut}` : "aucune réponse"}
                ligne2="port 9200, 7 index"
              />
              <Composant
                icone={Gauge}
                nom="API et direct"
                ton={connecte ? "vert" : "orange"}
                etat={connecte ? "En marche" : "Direct coupé"}
                ligne1={`${sante.clients_direct} navigateur${sante.clients_direct > 1 ? "s" : ""} en direct`}
                ligne2="port 8000"
              />
            </>
          )}
        </div>

        <Carte titre="Chemin des données" droite="nombre de documents depuis la création des index">
          {!chemin ? (
            <Squelette className="h-[190px] w-full" />
          ) : (
            <div className="flex items-end gap-2">
              {ETAPES.map((e, i) => (
                <div key={e.cle} className="contents">
                  <div className="flex flex-1 flex-col items-center gap-2">
                    <div className="flex h-[140px] w-full items-end justify-center">
                      <div
                        className={`flex w-full max-w-[180px] items-center justify-center rounded-lg text-lg font-semibold text-white ${e.couleur}`}
                        style={{ height: `${Math.max(34, Math.sqrt(chemin[e.cle] / max) * 140)}px` }}
                      >
                        {nombre(chemin[e.cle])}
                      </div>
                    </div>
                    <div className="font-medium">{e.libelle}</div>
                  </div>
                  {i < ETAPES.length - 1 && <span className="mb-9 text-lg text-texte-3">›</span>}
                </div>
              ))}
            </div>
          )}
        </Carte>

        <Carte titre="Fichiers des modèles" droite="systeme/modeles/, lus par le cœur au démarrage" corps="px-5 pt-2 pb-3">
          {!sante ? (
            <Squelette className="h-32 w-full" />
          ) : (
            <ul className="divide-y divide-bordure">
              {sante.modeles.map((m) => (
                <li key={m.fichier} className="flex items-center gap-3 py-2.5">
                  <span className="flex-1 font-mono text-xs">{m.fichier}</span>
                  <span className="text-xs text-texte-3">{m.modifie_le ? dateHeure(m.modifie_le) : ""}</span>
                  <Pastille ton={m.present ? "vert" : "orange"}>{m.present ? "Présent" : "Manquant"}</Pastille>
                </li>
              ))}
            </ul>
          )}
          <p className="mt-2 text-xs text-texte-3">Les fichiers .joblib et .pt viennent du Drive (voir systeme/modeles/README.md).</p>
        </Carte>
      </Contenu>
    </>
  );
}
