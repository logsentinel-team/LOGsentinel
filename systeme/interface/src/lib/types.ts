// Formats échangés avec l'API : docs/contrats.md, parties 3 à 10. Un champ ajouté ici doit d'abord exister là-bas.

export type Couleur = "rouge" | "orange";
export type StatutAlerte = "ouverte" | "vue" | "resolue";
export type StatutDiagnostic =
  | "en_attente"
  | "ok"
  | "sans_trace"
  | "trace_introuvable"
  | "trace_incomplete"
  | "erreur_modele"
  | "incertain";
export type SourceDetection = "regle_jamais_vu" | "regle_maximum" | "deeplog" | "ocsvm";

export const TYPES_PANNE = [
  "Data_corruptBlk",
  "Data_corruptMeta",
  "Data_cutBlk",
  "Data_cutMeta",
  "Data_lossBlk",
  "Data_lossMeta",
  "Net_disconnectDN",
  "Proc_killDN",
  "Proc_suspendDN",
  "Sys_deadDN",
  "Sys_panicDN",
] as const;

export interface DetectionSurLigne {
  source: SourceDetection;
  couleur: Couleur;
  resume: string;
}

export interface Ligne {
  horodatage: string;
  noeud_id: string;
  role: string;
  fichier: string;
  niveau: string;
  composant: string;
  message: string;
  evenement: string | null;
  block_ids: string[];
  trace_id: string | null;
  ingere_le?: string;
  detection?: DetectionSurLigne;
}

export interface Span {
  trace_id: string;
  span_id: string;
  parent_id: string | null;
  operation: string;
  role: string;
  agent: string;
  machine: string;
  debut: string;
  fin: string | null;
  duree_ms: number | null;
  erreur: string | null;
  titre_trace?: string | null;
}

export interface Trace {
  trace_id: string;
  titre: string;
  debut: string;
  fin: string;
  nb_spans: number;
  statut: string;
}

export interface TraceLiee {
  trace_id: string | null;
  trace: Trace | null;
  spans: Span[];
}

export interface Detection {
  detection_id: string;
  horodatage: string;
  block_id: string;
  session_numero: number;
  source: SourceDetection;
  couleur: Couleur;
  evenement: string | null;
  score: number | null;
  seuil: number | null;
  details: Record<string, unknown>;
}

export interface Raison {
  colonne: string;
  valeur: number;
  contribution: number;
  phrase: string;
}

export interface RaisonDetection {
  type: string;
  evenement?: string | null;
  valeur?: number | null;
  habituel?: number | null;
}

export interface Diagnostic {
  statut: StatutDiagnostic;
  type: string | null;
  confiance: number | null;
  second_type: string | null;
  second_confiance: number | null;
  modele: string;
}

export interface Explication {
  etat: "en_attente" | "prete";
  texte: string;
  raisons_detection: RaisonDetection[];
  raisons_diagnostic: Raison[];
  hesitation: Raison[];
  fiche: { sens: string; verifier: string } | null;
}

export interface EntreeHistorique {
  horodatage: string;
  source: string;
  couleur: string;
  resume: string;
}

export interface Alerte {
  alerte_id: string;
  block_id: string;
  cree_le: string;
  mis_a_jour_le: string;
  couleur: Couleur;
  statut: StatutAlerte;
  trace_id: string | null;
  nb_detections: number;
  derniere_detection: { source: string; score: number | null; seuil: number | null; session_numero: number };
  diagnostic: Diagnostic;
  explication: Explication;
  historique: EntreeHistorique[];
}

export interface Noeud {
  noeud_id: string;
  role: "namenode" | "datanode";
  ip: string | null;
  dossier: string;
  etat: "actif" | "silencieux" | "arrete" | string;
  derniere_ligne_le: string;
  nb_lignes: number;
  lignes_par_seconde: number;
  activite: number[];
}

export interface Stats {
  lignes_par_seconde: number;
  alertes_rouges: number;
  alertes_orange: number;
  alertes_resolues: number;
  noeuds_actifs: number;
  noeuds_total: number;
  datanodes_total: number;
  sessions_notees: number;
  debit: { t: string; lignes_par_seconde: number }[];
  detections_par_minute: { t: string; deeplog: number; regles: number; ocsvm: number }[];
  types_panne: { type: string; nombre: number }[];
}

export interface Sonde {
  ok: boolean;
  reponse: Record<string, unknown> | null;
}

export interface Sante {
  api: string;
  opensearch: { ok: boolean; statut: string | null };
  collecteur: Sonde;
  simulateur: Sonde;
  adaptateur: { derniere_ligne_le: string | null; il_y_a_s: number | null };
  chemin: { lignes: number; sessions: number; detections: number; alertes: number; diagnostics: number } | null;
  modeles: { fichier: string; present: boolean; modifie_le: string | null }[];
  clients_direct: number;
}

export interface FicheModele {
  nom: string;
  role: string;
  couleur: string;
  detail: string;
  test: {
    precision: number | null;
    rappel: number | null;
    f1: number | null;
    delai_median_s?: number | null;
    pire_type?: string;
    f1_pire_type?: number | null;
    f1_par_type?: Record<string, number | null>;
  };
}

export interface Modeles {
  modeles: FicheModele[];
  choix_x: { x: string; f1_val: number; fausses_alertes: number; manques: number; sessions_par_bloc: number }[];
  x_retenu: string;
  fichiers: Sante["modeles"];
}

export interface EtatSimulateur {
  en_marche: boolean;
  vitesse: number;
  nb_datanodes: number;
  heure_cluster?: string;
}

export type MessageDirect =
  | { type: "alerte"; donnees: Alerte }
  | { type: "detection"; donnees: Detection }
  | { type: "lignes"; donnees: Ligne[] }
  | { type: "noeuds"; donnees: Noeud[] }
  | { type: "stats"; donnees: Stats };
