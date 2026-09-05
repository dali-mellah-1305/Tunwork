import type { Metadata } from "next";
import type { ReactNode } from "react";
import { AuthProvider } from "@/context/AuthContext";
import { ToastProvider } from "@/context/ToastContext";
import { Navbar } from "@/components/layout/Navbar";
import { Footer } from "@/components/layout/Footer";
import { ChromeGate } from "@/components/layout/ChromeGate";
import "@/styles/globals.css";

export const metadata: Metadata = {
  title: "TunWork - Un CV qui passe les filtres, écrit avec vous",
  description:
    "Générez un CV optimisé pour les filtres ATS grâce à l'intelligence artificielle : suggestions personnalisées, adaptation multilingue et scoring de pertinence.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="fr">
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
