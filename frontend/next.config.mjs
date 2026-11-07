const API_URL = process.env.API_URL || "http://127.0.0.1:8000";

/** @type {import('next').NextConfig} */
const nextConfig = {
  distDir: process.env.NEXT_DIST_DIR || ".next",
  reactStrictMode: true,
  experimental: {
    // Le proxy de rewrites de Next.js coupe toute requete au-dela de 30 s par
    // defaut (cf. `proxyTimeout || 30000` dans next/dist/server/lib/router-utils/
    // proxy-request.js). L'import d'un CV scanne depasse ce seuil de façon
    // normale : envoi du PDF/de l'image brut au service PaddleX, analyse du
    // document par PaddleOCR-VL (layout et texte), puis structuration par l'IA.
    // La connexion etait alors fermee cote proxy pendant que les services
    // travaillaient encore, et le navigateur ne recevait qu'un 500 sans corps
    // JSON — donc un message d'erreur generique, sans rapport avec la cause
    // reelle.
    //
    // Valeur volontairement superieure au timeout client (CV_IMPORT_TIMEOUT_MS
    // = 870 s dans services/apiClient.ts, lui-meme > OCR max 660 s + budget IA
    // 170 s) : c'est ainsi le client qui abandonne en premier, avec un message
    // explicite, plutot que le proxy avec un 500 opaque.
    proxyTimeout: 900000,
  },
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${API_URL}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
