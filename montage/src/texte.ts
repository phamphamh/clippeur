import { measureText } from "@remotion/layout-utils";

// Taille de police la plus grande (≤ taille) pour que chaque ligne tienne dans la largeur.
export const tailleQuiTient = (lignes: string[], fontFamily: string, poids: number, taille: number, largeur: number, espacement = 0) => {
  let t = taille;
  for (const l of lignes) {
    const w = measureText({ text: l, fontFamily, fontSize: taille, fontWeight: poids, letterSpacing: `${espacement}px` }).width;
    if (w > 0) t = Math.min(t, (taille * largeur) / w);
  }
  return Math.floor(t);
};

// Style « Chrollo » : blanc, contour noir épais, ombre portée.
export const styleContour = (taille: number, couleur: string) => ({
  color: couleur,
  WebkitTextStroke: `${Math.round(taille * 0.2)}px #000`,
  paintOrder: "stroke fill" as const,
  textShadow: `0 ${Math.round(taille * 0.07)}px 0 #000, 0 ${Math.round(taille * 0.1)}px ${Math.round(taille * 0.18)}px rgba(0,0,0,0.55)`,
});
