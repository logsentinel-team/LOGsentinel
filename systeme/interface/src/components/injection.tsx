// Fenêtre « Injecter des anomalies » (maquette : Fenêtres et états) et champs communs à l'écran Démo.
import { Info, Minus, Plus, Zap } from "lucide-react";
import { useState } from "react";
import { api, ErreurApi } from "@/lib/api";
import { cn } from "@/lib/format";
import { noter } from "@/lib/journal";
import { TYPES_PANNE } from "@/lib/types";
import { useNotifier } from "./notifications";
import { Bouton, Etiquette, Fenetre } from "./ui";

export function Compteur({ valeur, changer, min, max, desactive }: {
  valeur: number;
  changer: (v: number) => void;
  min: number;
  max: number;
  desactive?: boolean;
}) {
  return (
    <div className="inline-flex h-9 items-center rounded-lg border border-bordure bg-carte">
      <button
        className="flex h-full w-10 items-center justify-center text-texte-2 hover:text-texte disabled:opacity-40"
        onClick={() => changer(Math.max(min, valeur - 1))}
        disabled={desactive || valeur <= min}
        aria-label="Moins"
      >
        <Minus className="size-4" />
      </button>
      <span className="w-12 text-center font-medium tabular-nums">{valeur}</span>
      <button
        className="flex h-full w-10 items-center justify-center text-texte-2 hover:text-texte disabled:opacity-40"
        onClick={() => changer(Math.min(max, valeur + 1))}
        disabled={desactive || valeur >= max}
        aria-label="Plus"
      >
        <Plus className="size-4" />
      </button>
    </div>
  );
}

export function ChoixTypePanne({ valeur, changer, compact }: { valeur: string; changer: (v: string) => void; compact?: boolean }) {
  if (compact) {
    return (
      <select
        value={valeur}
        onChange={(e) => changer(e.target.value)}
        className="h-9 w-full rounded-lg border border-bordure bg-carte px-3 text-sm focus:outline-2 focus:outline-accent"
      >
        {TYPES_PANNE.map((t) => (
          <option key={t}>{t}</option>
        ))}
      </select>
    );
  }
  return (
    <div className="grid grid-cols-2 gap-2">
      {TYPES_PANNE.map((t) => (
        <button
          key={t}
          onClick={() => changer(t)}
          className={cn(
            "flex h-10 items-center gap-2 rounded-lg border px-3 text-left text-sm",
            t === valeur ? "border-accent bg-accent-doux ring-1 ring-accent" : "border-bordure hover:bg-discret",
          )}
        >
          <span className={cn("size-3.5 rounded-full border", t === valeur ? "border-[4px] border-accent bg-white" : "border-bordure")} />
          {t}
        </button>
      ))}
    </div>
  );
}

export async function injecter(typePanne: string, nombre: number, notifier: ReturnType<typeof useNotifier>) {
  try {
    await api.demo.injecter(typePanne, nombre);
    noter(`Injection : ${nombre} bloc${nombre > 1 ? "s" : ""} ${typePanne}`);
    notifier({ ton: "vert", titre: "Anomalies injectées", texte: `${nombre} bloc${nombre > 1 ? "s" : ""} ${typePanne}` });
    return true;
  } catch (e) {
    const message = e instanceof ErreurApi ? e.message : "Erreur inconnue";
    noter(`Injection refusée : ${message}`, false);
    notifier({ ton: "rouge", titre: "Injection impossible", texte: message });
    return false;
  }
}

export function FenetreInjection() {
  const [ouverte, setOuverte] = useState(false);
  const [typePanne, setTypePanne] = useState<string>("Proc_killDN");
  const [nombre, setNombre] = useState(3);
  const [envoi, setEnvoi] = useState(false);
  const notifier = useNotifier();

  const envoyer = async () => {
    setEnvoi(true);
    if (await injecter(typePanne, nombre, notifier)) setOuverte(false);
    setEnvoi(false);
  };

  return (
    <>
      <Bouton variante="principal" icone={Zap} onClick={() => setOuverte(true)}>
        Injecter des anomalies
      </Bouton>
      <Fenetre
        ouverte={ouverte}
        changer={setOuverte}
        titre="Injecter des anomalies"
        sousTitre="Le simulateur ajoute de vrais blocs anormaux du test, avec leur trace. Les modèles ne savent pas lesquels."
        icone={Zap}
        pied={
          <>
            <Bouton onClick={() => setOuverte(false)}>Annuler</Bouton>
            <Bouton variante="principal" icone={Zap} chargement={envoi} onClick={envoyer}>
              Injecter {nombre} bloc{nombre > 1 ? "s" : ""}
            </Bouton>
          </>
        }
      >
        <Etiquette>Type de panne</Etiquette>
        <ChoixTypePanne valeur={typePanne} changer={setTypePanne} />
        <div className="space-y-2">
          <Etiquette>Nombre de blocs</Etiquette>
          <Compteur valeur={nombre} changer={setNombre} min={1} max={50} />
        </div>
        <div className="flex items-center gap-2 rounded-lg bg-discret px-3 py-2.5 text-xs text-texte-2">
          <Info className="size-4 shrink-0" />
          Les blocs injectés arrivent dans le flux au rythme du simulateur ; l'alerte suit dès la première détection.
        </div>
      </Fenetre>
    </>
  );
}
