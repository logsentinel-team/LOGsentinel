import { SearchX } from "lucide-react";
import { lazy, Suspense } from "react";
import { Link, Route, Routes } from "react-router-dom";
import { BarreLaterale, Contenu, EnTete } from "@/components/mise-en-page";
import { FournisseurNotifications } from "@/components/notifications";
import { Carte, Squelette, Vide } from "@/components/ui";
import { FournisseurDirect } from "@/lib/direct";

// Un fichier par écran, chargé à la première visite
const TableauDeBord = lazy(() => import("@/pages/TableauDeBord"));
const Alertes = lazy(() => import("@/pages/Alertes"));
const DetailAlerte = lazy(() => import("@/pages/DetailAlerte"));
const FluxDirect = lazy(() => import("@/pages/FluxDirect"));
const Noeuds = lazy(() => import("@/pages/Noeuds"));
const Sante = lazy(() => import("@/pages/Sante"));
const Modeles = lazy(() => import("@/pages/Modeles"));
const Demo = lazy(() => import("@/pages/Demo"));

function PageIntrouvable() {
  return (
    <>
      <EnTete titre="Page introuvable" />
      <Contenu>
        <Carte>
          <Vide
            icone={SearchX}
            ton="neutre"
            titre="Cette page n'existe pas"
            texte="L'adresse ne correspond à aucun écran de LogSentinel."
            action={
              <Link to="/" className="text-sm font-medium text-accent hover:underline">
                Revenir au tableau de bord
              </Link>
            }
          />
        </Carte>
      </Contenu>
    </>
  );
}

function Chargement() {
  return (
    <div className="space-y-5 px-8 py-6">
      <Squelette className="h-10 w-72" />
      <Squelette className="h-64 w-full" />
    </div>
  );
}

export default function App() {
  return (
    <FournisseurDirect>
      <FournisseurNotifications>
        <div className="flex min-h-screen">
          <BarreLaterale />
          <main className="min-w-0 flex-1 overflow-x-clip">
            <Suspense fallback={<Chargement />}>
              <Routes>
                <Route path="/" element={<TableauDeBord />} />
                <Route path="/alertes" element={<Alertes />} />
                <Route path="/alertes/:id" element={<DetailAlerte />} />
                <Route path="/flux" element={<FluxDirect />} />
                <Route path="/noeuds" element={<Noeuds />} />
                <Route path="/sante" element={<Sante />} />
                <Route path="/modeles" element={<Modeles />} />
                <Route path="/demo" element={<Demo />} />
                <Route path="*" element={<PageIntrouvable />} />
              </Routes>
            </Suspense>
          </main>
        </div>
      </FournisseurNotifications>
    </FournisseurDirect>
  );
}
