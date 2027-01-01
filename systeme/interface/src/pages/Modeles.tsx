// Modèles : les modèles figés, leur rôle et leurs résultats sur la partie test (lus dans les fichiers de résultats).
import { useEffect, useState } from "react";
import { Contenu, EnTete } from "@/components/mise-en-page";
import { Carte, Pastille, Squelette } from "@/components/ui";
import { api } from "@/lib/api";
import { cn, decimal, duree, nombre, score } from "@/lib/format";
import type { Modeles as TypeModeles } from "@/lib/types";

const BARRES: Record<string, string> = { rouge: "bg-alerte", orange: "bg-suspect", violet: "bg-diagnostic", bleu: "bg-accent" };

export default function Modeles() {
  const [donnees, setDonnees] = useState<TypeModeles | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);

  useEffect(() => {
    api.modeles().then(setDonnees, (e) => setErreur(e.message));
  }, []);

  const meilleurX = donnees?.choix_x.find((c) => c.x === donnees.x_retenu);
  const blocEntier = donnees?.choix_x.find((c) => c.x === "infini");

  return (
    <>
      <EnTete titre="Modèles" sousTitre="Les modèles figés, leur rôle et leurs résultats sur la partie test" />
      <Contenu>
        {erreur && <p className="text-alerte-texte">Impossible de lire les modèles : {erreur}</p>}
        <div className="grid grid-cols-4 gap-4">
          {!donnees
            ? [0, 1, 2, 3].map((i) => <Squelette key={i} className="h-[220px]" />)
            : donnees.modeles.map((m) => {
                const diagnostic = m.nom.startsWith("XGBoost");
                const principal = m.nom === "Règles" ? m.test.precision : m.test.f1;
                return (
                  <div key={m.nom} className="rounded-xl border border-bordure bg-carte p-5 shadow-carte">
                    <div className={cn("h-1 w-8 rounded-full", BARRES[m.couleur] ?? "bg-accent")} />
                    <div className="mt-3 text-[15px] font-semibold">{m.nom}</div>
                    <div className="text-xs text-texte-2">{m.role}</div>
                    <div className="mt-3 text-[28px] leading-[34px] font-semibold tabular-nums">{score(principal)}</div>
                    <div className="text-xs font-medium text-texte-2">
                      {m.nom === "Règles" ? "précision sur test" : diagnostic ? "F1 macro sur test" : "F1 sur test"}
                    </div>
                    <dl className="mt-3 grid grid-cols-2 gap-y-1 text-xs">
                      <dt className="text-texte-3">Précision</dt>
                      <dd className="text-right tabular-nums">{score(m.test.precision)}</dd>
                      <dt className="text-texte-3">Rappel</dt>
                      <dd className="text-right tabular-nums">{score(m.test.rappel)}</dd>
                      <dt className="text-texte-3">F1</dt>
                      <dd className="text-right tabular-nums">{score(m.test.f1)}</dd>
                      {m.test.delai_median_s !== undefined && (
                        <>
                          <dt className="text-texte-3">Délai médian</dt>
                          <dd className="text-right tabular-nums">{duree(m.test.delai_median_s)}</dd>
                        </>
                      )}
                      {m.test.pire_type && (
                        <>
                          <dt className="text-texte-3">Type le plus dur</dt>
                          <dd className="text-right">
                            {m.test.pire_type} ({score(m.test.f1_pire_type)})
                          </dd>
                        </>
                      )}
                    </dl>
                    <p className="mt-3 text-xs text-texte-2">{m.detail}</p>
                  </div>
                );
              })}
        </div>

        <div className="grid grid-cols-[1fr_380px] items-start gap-4">
          <Carte titre="Choix de la durée de session X (sur validation)" droite="le plus petit X à moins de 0,01 du meilleur F1" corps="px-5 pt-3 pb-4">
            {!donnees ? (
              <Squelette className="h-64 w-full" />
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="bg-discret text-left text-[11px] font-semibold tracking-[0.06em] text-texte-2 uppercase">
                    <th className="rounded-l-md py-2.5 pl-3">X</th>
                    <th className="py-2.5">F1 val</th>
                    <th className="py-2.5">Fausses alertes</th>
                    <th className="py-2.5">Manqués</th>
                    <th className="rounded-r-md py-2.5">Sessions par bloc</th>
                  </tr>
                </thead>
                <tbody>
                  {donnees.choix_x.map((c) => {
                    const retenu = c.x === donnees.x_retenu;
                    return (
                      <tr key={c.x} className={cn(retenu && "bg-accent-doux font-medium text-accent")}>
                        <td className="rounded-l-md py-2 pl-3">
                          <span className="flex items-center gap-2">
                            {c.x === "infini" ? "bloc entier" : `${c.x} s`}
                            {retenu && <Pastille ton="bleu">choisi</Pastille>}
                          </span>
                        </td>
                        <td className="py-2 tabular-nums">{decimal(c.f1_val, 4)}</td>
                        <td className="py-2 tabular-nums">{nombre(c.fausses_alertes)}</td>
                        <td className="py-2 tabular-nums">{nombre(c.manques)}</td>
                        <td className="rounded-r-md py-2 tabular-nums">{decimal(c.sessions_par_bloc, 1)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
            {meilleurX && blocEntier && (
              <p className="mt-3 text-xs text-texte-2">
                X = {meilleurX.x} s : F1 de {decimal(meilleurX.f1_val, 4)} contre {decimal(blocEntier.f1_val, 4)} pour le bloc entier,
                mais l'alerte peut partir pendant la vie du bloc, sans attendre sa fin.
              </p>
            )}
          </Carte>

          <Carte titre="XGBoost v3 : F1 par type de panne" droite="test" corps="px-5 pt-3 pb-4">
            {!donnees ? (
              <Squelette className="h-64 w-full" />
            ) : (
              <ul className="space-y-2.5">
                {Object.entries(donnees.modeles.find((m) => m.test.f1_par_type)?.test.f1_par_type ?? {})
                  .sort((a, b) => (b[1] ?? 0) - (a[1] ?? 0))
                  .map(([type, f1]) => (
                    <li key={type}>
                      <div className="flex justify-between text-xs">
                        <span className="font-medium">{type}</span>
                        <span className="text-texte-2 tabular-nums">{score(f1)}</span>
                      </div>
                      <div className="mt-1 h-1.5 rounded-full bg-discret">
                        <div className={cn("h-full rounded-full", (f1 ?? 0) >= 0.8 ? "bg-diagnostic" : "bg-suspect")} style={{ width: `${(f1 ?? 0) * 100}%` }} />
                      </div>
                    </li>
                  ))}
              </ul>
            )}
          </Carte>
        </div>
      </Contenu>
    </>
  );
}
