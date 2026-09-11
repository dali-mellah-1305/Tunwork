import type { Metadata } from "next";
import type { ReactNode } from "react";
import { AuthProvider } from "@/context/AuthContext";
import { ToastProvider } from "@/context/ToastContext";
import { Navbar } from "@/components/layout/Navbar";
import { Footer } from "@/components/layout/Footer";
import { ChromeGate } from "@/components/layout/ChromeGate";
import { FONT_VARIABLES_CLASSNAME } from "@/styles/fonts";
import "@/styles/globals.css";

export const metadata: Metadata = {
  title: "TunWork - Un CV qui passe les filtres, écrit avec vous",
  description:
    "Générez un CV optimisé pour les filtres ATS grâce à l'intelligence artificielle : suggestions personnalisées, adaptation multilingue et scoring de pertinence.",
};

/**
 * Les classes de variables next/font vont sur <html>, PAS <body> : globals.css
 * declare `--font-sans: var(--font-app-sans), ...` dans un bloc `:root` (qui
 * cible <html>). Une propriete CSS personnalisee n'herite que vers le BAS -
 * la poser sur <body> (descendant de :root) rendait `--font-app-sans`
 * indisponible au moment ou `--font-sans` se calcule sur :root, ce qui
 * invalidait silencieusement toute la chaine (`--font-sans`, donc
 * `--cv-body-font`, donc `font-family` sur TOUTE la page) : verifie sur un
 * export PDF reel, qui retombait sur Times New Roman malgre neuf presets de
 * polices differents (voir plan_modelcv.md, cause racine reelle - la simple
 * presence des `@font-face` dans le CSS ne suffisait pas a la faire resoudre).
 */
export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="fr" className={FONT_VARIABLES_CLASSNAME}>
      <body>
        <ToastProvider>
          <AuthProvider>
            <ChromeGate>
              <Navbar />
            </ChromeGate>
            <main>{children}</main>
            <ChromeGate>
              <Footer />
            </ChromeGate>
          </AuthProvider>
        </ToastProvider>
      </body>
    </html>
  );
}
