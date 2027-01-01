import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...classes: ClassValue[]) {
  return twMerge(clsx(classes));
}

const nombres = new Intl.NumberFormat("fr-FR");
const decimales = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });

export function nombre(n: number | null | undefined) {
  return n === null || n === undefined ? "·" : nombres.format(n);
}

export function decimal(n: number | null | undefined, chiffres = 1) {
  if (n === null || n === undefined) return "·";
  return new Intl.NumberFormat("fr-FR", { maximumFractionDigits: chiffres, minimumFractionDigits: chiffres }).format(n);
}

export function parSeconde(n: number | null | undefined) {
  return n === null || n === undefined ? "·" : decimales.format(n);
}

export function pourcent(n: number | null | undefined) {
  return n === null || n === undefined ? "·" : `${Math.round(n * 100)} %`;
}

/** Score entre 0 et 1 à trois décimales, virgule française (0,997). */
export function score(n: number | null | undefined) {
  return decimal(n, 3);
}

/** Heure d'un horodatage, dans le fuseau du navigateur : 14:32:05. */
export function heure(iso: string | null | undefined) {
  if (!iso) return "·";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "·" : d.toLocaleTimeString("fr-FR", { hour12: false });
}

export function dateHeure(iso: string | null | undefined) {
  if (!iso) return "·";
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? "·"
    : `${d.toLocaleDateString("fr-FR", { day: "2-digit", month: "2-digit" })} ${d.toLocaleTimeString("fr-FR", { hour12: false })}`;
}

export function duree(secondes: number | null | undefined) {
  if (secondes === null || secondes === undefined) return "·";
  if (secondes < 1) return `${Math.round(secondes * 1000)} ms`;
  if (secondes < 60) return `${decimales.format(secondes)} s`;
  const minutes = Math.floor(secondes / 60);
  if (minutes < 60) return `${minutes} min ${Math.round(secondes % 60)} s`;
  return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

export function ecartSecondes(debut: string, fin: string) {
  return (new Date(fin).getTime() - new Date(debut).getTime()) / 1000;
}
