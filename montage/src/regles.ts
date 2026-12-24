export const LARGEUR = 1080;
export const HAUTEUR = 1920;

// Zone sûre TikTok (reprise du modèle personnal-brand/motion, OUTILS.md) : tout texte reste dans
// x 96 → 880, y 240 → 1380. En haut les onglets, en bas pseudo + légende + son, à droite les icônes.
export const ZONE = { gauche: 96, droite: 880, haut: 240, bas: 1380 };
export const ZONE_LARGEUR = ZONE.droite - ZONE.gauche; // 784
export const ZONE_CENTRE_X = (ZONE.gauche + ZONE.droite) / 2; // 488 : on centre le texte sur la zone, pas sur l'image

export const s2f = (s: number, fps: number) => Math.round(s * fps);
