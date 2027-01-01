// Journal des actions de démonstration faites depuis ce navigateur (écran Démo et contrôle).
import { useSyncExternalStore } from "react";

export interface EntreeJournal {
  moment: string;
  texte: string;
  ok: boolean;
}

const CLE = "logsentinel.journal";
const ecouteurs = new Set<() => void>();

function lire(): EntreeJournal[] {
  try {
    return JSON.parse(sessionStorage.getItem(CLE) ?? "[]");
  } catch {
    return [];
  }
}

let entrees = lire();

export function noter(texte: string, ok = true) {
  entrees = [{ moment: new Date().toISOString(), texte, ok }, ...entrees].slice(0, 50);
  try {
    sessionStorage.setItem(CLE, JSON.stringify(entrees));
  } catch {
    /* stockage indisponible : le journal vit le temps de la page */
  }
  ecouteurs.forEach((e) => e());
}

export function useJournal() {
  return useSyncExternalStore(
    (e) => {
      ecouteurs.add(e);
      return () => ecouteurs.delete(e);
    },
    () => entrees,
  );
}
