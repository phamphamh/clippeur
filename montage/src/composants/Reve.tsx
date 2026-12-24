import React from "react";
import { Img, interpolate, Loop, OffthreadVideo, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { usePolice } from "../police";
import { styleContour, tailleQuiTient } from "../texte";
import type { Calque } from "../types";

// Bulle de pensée façon BD : un nuage (vidéo, image ou texte dedans) au-dessus de la tête de l'avatar,
// relié à la tête (x, y) par 3 petites bulles en diagonale.

const BORD = 12; // contour noir, en px
const RETARD_BULLE = 0.08; // s entre deux petites bulles
const RETARD_NUAGE = 0.24; // le nuage gonfle après les 3 bulles

// Le nuage = une ellipse centrale + 9 bosses, en unités relatives à sa boîte (0 → 1).
const FORMES = [
  { cx: 0.5, cy: 0.5, rx: 0.36, ry: 0.34 },
  ...Array.from({ length: 9 }, (_, k) => {
    const a = (k * 40 + 10) * (Math.PI / 180);
    return { cx: 0.5 + 0.31 * Math.cos(a), cy: 0.5 + 0.29 * Math.sin(a), rx: 0.16 + 0.03 * (k % 2), ry: 0.18 + 0.02 * (k % 3 === 0 ? 1 : 0) };
  }),
];

const elastique = (frame: number, fps: number, retard: number) =>
  spring({ frame: frame - Math.round(retard * fps), fps, config: { damping: 8, stiffness: 190, mass: 0.7 } });

const Contenu: React.FC<{ c: Calque; largeur: number }> = ({ c, largeur }) => {
  const { fps } = useVideoConfig();
  const { fontFamily, poids, pret } = usePolice("Luckiest Guy");
  const plein: React.CSSProperties = { width: "100%", height: "100%", objectFit: "cover" };
  if (c.src && c.estImage) return <Img src={staticFile(c.src)} style={plein} />;
  if (c.src) {
    const depuis = Math.round((c.depuis ?? 0) * fps);
    const video = <OffthreadVideo src={staticFile(c.src)} trimBefore={depuis} muted style={plein} />;
    // Vidéo plus courte que le calque : elle repart du début.
    if (c.dureeClip) {
      const boucle = Math.floor((c.dureeClip - (c.depuis ?? 0)) * fps) - 1;
      if (boucle > 0) return <Loop durationInFrames={boucle}>{video}</Loop>;
    }
    return video;
  }
  if (!pret || !c.texte) return null;
  const taille = tailleQuiTient([c.texte], fontFamily, poids, c.taille ?? 150, largeur * 0.7);
  return (
    <div style={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center", fontFamily, fontWeight: poids, fontSize: taille, whiteSpace: "nowrap", ...styleContour(taille, c.couleur ?? "#FFFFFF") }}>
      {c.texte}
    </div>
  );
};

export const Reve: React.FC<{ c: Calque }> = ({ c }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const t = frame / fps;
  const reste = durationInFrames - frame;

  // Place du nuage et des bulles : calculée par src/preparer.mjs (geometrieReve), dans la zone sûre.
  const n = c.nuage;
  if (!n) return null;
  const { W, H, cx, cy, bx, bulles } = n;
  const hx = (c.x ?? 0.5) * 1080;

  // Animation : bulles une par une, puis le nuage gonfle ; flottement ; disparition rapide.
  const flotte = Math.sin((2 * Math.PI * t) / 1.5) * 6;
  const k = interpolate(reste, [0, 4], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const sortieEchelle = 1 - 0.3 * k;
  const opacite = 1 - k;
  const pop = elastique(frame, fps, RETARD_NUAGE);
  const id = `reve-${Math.round(c.debut * 1000)}-${Math.round(hx)}`;

  return (
    <div style={{ position: "absolute", inset: 0, opacity: opacite }}>
      <svg width={0} height={0} style={{ position: "absolute" }}>
        <defs>
          <clipPath id={id} clipPathUnits="objectBoundingBox">
            {FORMES.map((e, i) => (
              <ellipse key={i} {...e} />
            ))}
          </clipPath>
        </defs>
      </svg>
      {bulles.map((b, i) => {
        const e = elastique(frame, fps, i * RETARD_BULLE);
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: b.x - b.r,
              top: b.y - b.r + flotte * 0.5,
              width: 2 * b.r,
              height: 2 * b.r,
              borderRadius: "50%",
              background: "#fff",
              border: `${Math.max(5, BORD * 0.7)}px solid #000`,
              boxSizing: "border-box",
              transform: `scale(${e * sortieEchelle})`,
              boxShadow: "0 6px 10px rgba(0,0,0,0.35)",
            }}
          />
        );
      })}
      <div
        style={{
          position: "absolute",
          left: cx - W / 2,
          top: cy - H / 2 + flotte,
          width: W,
          height: H,
          transform: `scale(${pop * sortieEchelle})`,
          transformOrigin: `${((bx - (cx - W / 2)) / W) * 100}% 100%`,
          filter: "drop-shadow(0 14px 18px rgba(0,0,0,0.45))",
        }}
      >
        <svg width={W} height={H} viewBox="0 0 1 1" preserveAspectRatio="none" style={{ position: "absolute", inset: 0, overflow: "visible" }}>
          {FORMES.map((e, i) => (
            <ellipse key={`n${i}`} {...e} fill="#000" stroke="#000" strokeWidth={2 * BORD} vectorEffect="non-scaling-stroke" />
          ))}
          {FORMES.map((e, i) => (
            <ellipse key={`b${i}`} {...e} fill="#fff" />
          ))}
        </svg>
        <div style={{ position: "absolute", inset: 0, clipPath: `url(#${id})`, WebkitClipPath: `url(#${id})` }}>
          <Contenu c={c} largeur={W} />
        </div>
      </div>
    </div>
  );
};
