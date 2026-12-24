import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";

// Flash : monte en 2 images jusqu'à la coupe, puis se dissipe sur « duree ».
export const AVANCE_FLASH = 2;
export type Fondu = { entree: number; tenue: number; sortie: number; opacite: number };

export const Flash: React.FC<{ duree: number; couleur: string; fondu?: Fondu | null }> = ({ duree, couleur, fondu }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (fondu) {
    // commence « entree » avant le temps du flash ; pleine couleur pendant « tenue » ; se dissout sur « sortie »
    const e = Math.max(1, Math.round(fondu.entree * fps));
    const h = Math.round(fondu.tenue * fps);
    const s = Math.max(1, Math.round(fondu.sortie * fps));
    const opacite = interpolate(frame, [0, e, e + h, e + h + s], [0, fondu.opacite, fondu.opacite, 0], {
      easing: Easing.inOut(Easing.quad), extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    return <AbsoluteFill style={{ backgroundColor: couleur, opacity: opacite }} />;
  }
  const d = Math.max(1, Math.round(duree * fps));
  const opacite =
    frame < AVANCE_FLASH
      ? (frame + 1) / (AVANCE_FLASH + 1)
      : interpolate(frame, [AVANCE_FLASH, AVANCE_FLASH + d], [1, 0], { easing: Easing.in(Easing.quad), extrapolateRight: "clamp" });
  return <AbsoluteFill style={{ backgroundColor: couleur, opacity: opacite }} />;
};
