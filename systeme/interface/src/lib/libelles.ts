// Textes affichés pour les valeurs du contrat. Un seul endroit, pour que tous les écrans disent la même chose.
import type { Alerte, RaisonDetection } from "./types";

export type Ton = "rouge" | "orange" | "vert" | "neutre" | "bleu" | "violet";

/** Sens des 29 événements de hdfs_v1/data/templates.csv, en clair. */
export const EVENEMENTS: Record<string, string> = {
  E1: "Bloc déjà présent ajouté",
  E2: "Vérification du bloc réussie",
  E3: "Bloc servi à un client",
  E4: "Erreur en servant le bloc",
  E5: "Début de réception",
  E6: "Bloc reçu, avec sa source",
  E7: "Erreur d'écriture du bloc",
  E8: "Réception interrompue",
  E9: "Bloc reçu",
  E10: "Erreur d'accusé de réception",
  E11: "Fin de réception sur un DataNode",
  E12: "Erreur de copie vers le nœud suivant",
  E13: "Paquet vide reçu",
  E14: "Erreur pendant la réception",
  E15: "Position du fichier de bloc modifiée",
  E16: "Bloc transmis",
  E17: "Échec du transfert du bloc",
  E18: "Début du transfert du bloc",
  E19: "Bloc rouvert",
  E20: "Suppression impossible : bloc inconnu",
  E21: "Bloc supprimé du disque",
  E22: "Bloc alloué par le NameNode",
  E23: "Bloc marqué à supprimer",
  E24: "Bloc retiré des réplications à faire",
  E25: "Réplication demandée",
  E26: "Confirmation au NameNode",
  E27: "Confirmation en double",
  E28: "Confirmation pour un fichier inconnu",
  E29: "Réplication en attente expirée",
};

export function evenement(code: string | null | undefined) {
  if (!code) return "Événement inconnu";
  return `${EVENEMENTS[code] ?? code} (${code})`;
}

export const SOURCES: Record<string, string> = {
  regle_jamais_vu: "Règle",
  regle_maximum: "Règle",
  deeplog: "DeepLog",
  ocsvm: "One-Class SVM",
  diagnostic: "Diagnostic",
};

export const TONS_SOURCE: Record<string, Ton> = {
  regle_jamais_vu: "rouge",
  regle_maximum: "rouge",
  deeplog: "orange",
  ocsvm: "rouge",
  diagnostic: "violet",
};

export const STATUTS: Record<string, string> = { ouverte: "Ouverte", vue: "Vue", resolue: "Résolue" };

export const ETATS_NOEUD: Record<string, { libelle: string; ton: Ton }> = {
  actif: { libelle: "Actif", ton: "vert" },
  silencieux: { libelle: "Silencieux", ton: "orange" },
  arrete: { libelle: "Arrêté", ton: "neutre" },
};

export function etatNoeud(etat: string) {
  return ETATS_NOEUD[etat] ?? { libelle: etat, ton: "neutre" as Ton };
}

/** Ce qui résume l'alerte dans les listes : le type diagnostiqué, ou ce qui manque. */
export function diagnosticCourt(a: Alerte) {
  const d = a.diagnostic;
  if (a.couleur === "orange") return "Suspect (DeepLog)";
  switch (d?.statut) {
    case "ok":
    case "incertain":
      return d.type ?? "Diagnostic sans type";
    case "trace_incomplete":
      return "Trace incomplète";
    case "trace_introuvable":
      return "Trace introuvable";
    case "sans_trace":
      return "Sans trace";
    case "erreur_modele":
      return "Erreur du modèle";
    default:
      return "Explication en attente";
  }
}

/** L'état de l'alerte dans les listes (colonne État). */
export function etatAlerte(a: Alerte): { libelle: string; ton: Ton } {
  if (a.statut === "resolue") return { libelle: "Résolue", ton: "neutre" };
  if (a.couleur === "orange") return { libelle: "À confirmer", ton: "orange" };
  switch (a.diagnostic?.statut) {
    case "ok":
      return { libelle: "Diagnostiquée", ton: "rouge" };
    case "incertain":
      return { libelle: "Incertain", ton: "orange" };
    case "trace_introuvable":
    case "trace_incomplete":
    case "sans_trace":
      return { libelle: "Sans diagnostic", ton: "neutre" };
    case "erreur_modele":
      return { libelle: "Erreur du modèle", ton: "neutre" };
    default:
      return { libelle: "En attente", ton: "bleu" };
  }
}

export function aUnDiagnostic(a: Alerte) {
  return ["ok", "incertain"].includes(a.diagnostic?.statut) && !!a.diagnostic.type;
}

/** Une raison de la détection (explication.raisons_detection) en titre et détail. */
export function raisonDetection(r: RaisonDetection) {
  const ev = r.evenement ? evenement(r.evenement) : "";
  const fois = (n?: number | null) => (n == null ? "" : `${n} fois`);
  switch (r.type) {
    case "jamais_vu":
      return { titre: "Événement jamais vu en normal", detail: r.valeur != null ? `${ev}, ${fois(r.valeur)}` : ev };
    case "au_dessus_maximum":
    case "maximum":
      return {
        titre: "Compte au-dessus du maximum normal",
        detail: r.habituel != null ? `${ev} : ${fois(r.valeur)}, au plus ${r.habituel} dans un bloc normal` : `${ev} : ${fois(r.valeur)}`,
      };
    case "deeplog":
      return { titre: "Événement inattendu pour DeepLog", detail: `${ev}, hors des 5 événements prévus` };
    case "ocsvm":
      return { titre: "Session anormale pour le One-Class SVM", detail: "compteurs de la session loin des sessions normales" };
    case "ecart_mediane":
    case "ecart":
      return { titre: ev || "Écart à l'habitude", detail: r.habituel != null ? `${fois(r.valeur)}, contre ${r.habituel} d'habitude` : fois(r.valeur) };
    default:
      return {
        titre: ev || r.type,
        detail: r.valeur != null ? `${fois(r.valeur)}${r.habituel != null ? `, contre ${r.habituel} d'habitude` : ""}` : "",
      };
  }
}

export function niveauConfiance(c: number | null | undefined) {
  if (c === null || c === undefined) return { libelle: "Confiance inconnue", ton: "neutre" as Ton };
  if (c >= 0.7) return { libelle: "Confiance élevée", ton: "vert" as Ton };
  if (c >= 0.5) return { libelle: "Confiance moyenne", ton: "orange" as Ton };
  return { libelle: "Confiance faible", ton: "orange" as Ton };
}
