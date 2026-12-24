import React from "react";
import { AbsoluteFill, Easing, Freeze, Img, interpolate, OffthreadVideo, random, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import type { Plan as PlanT } from "../types";

const DUREE_ENTREE = 0.4; // zoom flou d'entrée
const DUREE_PUNCH = 0.15;
const DUREE_SECOUSSE = 0.3;

const position = (c: PlanT["cadrage"]) =>
  typeof c === "number" ? `${c * 100}% 50%` : c === "gauche" ? "0% 50%" : c === "droite" ? "100% 50%" : c === "haut" ? "50% 0%" : c === "bas" ? "50% 100%" : "50% 50%";

const Media: React.FC<{ p: PlanT; style: React.CSSProperties; muet?: boolean }> = ({ p, style, muet }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (p.image) return <Img src={staticFile(p.src)} style={style} />;
  const video = (
    <OffthreadVideo
      src={staticFile(p.src)}
      trimBefore={Math.round(p.depuis * fps)}
      playbackRate={p.vitesse}
      muted={muet || p.volume === 0}
      volume={p.volume}
      style={style}
    />
  );
  // Clip trop court : on fige sa dernière image au lieu d'un écran noir.
  if (p.dureeClip != null) {
    const derniere = Math.floor(((p.dureeClip - p.depuis) / p.vitesse) * fps) - 2;
    if (frame > derniere) return <Freeze frame={Math.max(0, derniere)}>{video}</Freeze>;
  }
  return video;
};

// Écran coupé en deux (échange rapide) : chaque moitié 1080×960 montre une zone de la source
// centrée sur un visage. hf = hauteur de la zone en fraction de la source ; ratio = largeur/hauteur de la source.
// Grille de webcams : 2 moitiés, ou 4 bandes de 1080×480 (une par caméra) pour une discussion à plusieurs.
const DemiCadre: React.FC<{ p: PlanT; cx: number; cy: number; rang: number; muet: boolean; image?: string; hfBande?: number; libre?: boolean }> = ({ p, cx, cy, rang, muet, image, hfBande, libre }) => {
  const H = 1920 / (p.pile?.length ?? 2);
  if (image) {
    // une image fixe dans la bande (l'article que l'émission affiche), sur son propre fond flouté
    return (
      <div style={{ position: "absolute", left: 0, top: rang * H, width: 1080, height: H, overflow: "hidden", backgroundColor: "#111" }}>
        <Img src={staticFile(image)} style={{ position: "absolute", width: "100%", height: "100%", objectFit: "cover", filter: "blur(30px) brightness(0.55)", transform: "scale(1.15)" }} />
        <Img src={staticFile(image)} style={{ position: "absolute", left: 30, top: 30, width: 1020, height: H - 60, objectFit: "contain" }} />
      </div>
    );
  }
  const ratio = p.pileRatio ?? 16 / 9;
  const hf = hfBande ?? p.pileHauteur ?? 0.62;
  const wf = (hf * (1080 / H)) / ratio;
  const hauteurVideo = H / hf;
  const largeurVideo = hauteurVideo * ratio;
  let x0 = Math.min(Math.max(cx - wf / 2, 0), 1 - wf);
  let y0 = Math.min(Math.max(cy - hf / 2, 0), 1 - hf);
  if (p.grille && !libre) {
    // Grille de webcams 2×2 : on reste dans la case du visage (sinon on voit des bouts des voisins).
    const qx = cx < 0.5 ? 0 : 0.5;
    const qy = cy < 0.5 ? 0 : 0.5;
    x0 = Math.min(Math.max(cx - wf / 2, qx + 0.005), qx + 0.495 - wf);
    y0 = Math.min(Math.max(cy - hf / 2, qy + 0.005), qy + 0.495 - hf);
  }
  return (
    <div style={{ position: "absolute", left: 0, top: rang * H, width: 1080, height: H, overflow: "hidden" }}>
      <div style={{ position: "absolute", left: -x0 * largeurVideo, top: -y0 * hauteurVideo, width: largeurVideo, height: hauteurVideo }}>
        <Media p={p} style={{ width: "100%", height: "100%" }} muet={muet} />
      </div>
    </div>
  );
};

export const Plan: React.FC<{ p: PlanT }> = ({ p }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const t = frame / fps;
  const progres = durationInFrames > 1 ? frame / (durationInFrames - 1) : 0;

  // Zoom lent (Ken Burns pour les images)
  const z = Math.abs(p.zoom) / 100;
  let echelle = (p.zoom >= 0 ? 1 + z * progres : 1 + z * (1 - progres)) * (p.echelle ?? 1);
  let flou = 0;

  if (p.entree === "zoomFlou" && t < DUREE_ENTREE) {
    const e = interpolate(t, [0, DUREE_ENTREE], [0, 1], { easing: Easing.out(Easing.cubic), extrapolateRight: "clamp" });
    echelle *= 1.45 - 0.45 * e;
    flou = 26 * (1 - e);
  }
  for (const pt of p.punchs) {
    // zoom brusque qui reste (coupe « punch-in »), petit dépassement à l'arrivée
    const k = interpolate(t, [pt, pt + DUREE_PUNCH], [0, 1], { easing: Easing.out(Easing.back(2.2)), extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    echelle *= 1 + p.punchForce * k;
    if (t >= pt && t < pt + 0.08) flou = Math.max(flou, 6 * (1 - (t - pt) / 0.08));
  }
  let dx = 0;
  let dy = 0;
  let rot = 0;
  for (const st of p.secousses) {
    if (t >= st && t < st + DUREE_SECOUSSE) {
      const force = 1 - (t - st) / DUREE_SECOUSSE;
      dx += (random(`x${frame}`) * 2 - 1) * 34 * force;
      dy += (random(`y${frame}`) * 2 - 1) * 34 * force;
      rot += (random(`r${frame}`) * 2 - 1) * 1.6 * force;
      echelle *= 1 + 0.04 * force; // évite de voir les bords
    }
  }
  let gx = 0;
  let gy = 0;
  if (p.glisse) {
    const d = 0.04 * 1080 * progres;
    if (p.glisse === "gauche") gx = -d;
    if (p.glisse === "droite") gx = d;
    if (p.glisse === "haut") gy = -d;
    if (p.glisse === "bas") gy = d;
    echelle = Math.max(echelle, 1.1);
  }

  const transformation = `translate(${dx + gx}px, ${dy + gy}px) rotate(${rot}deg) scale(${echelle})`;
  const plein: React.CSSProperties = { width: "100%", height: "100%", objectFit: "cover", objectPosition: position(p.cadrage) };

  return (
    <AbsoluteFill style={{ backgroundColor: "#000", overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: transformation, filter: flou > 0.3 ? `blur(${flou}px)` : undefined }}>
        {p.ajustement === "flou" ? (
          <>
            <AbsoluteFill style={{ filter: "blur(40px) brightness(0.6)", transform: "scale(1.2)" }}>
              <Media p={p} style={plein} muet />
            </AbsoluteFill>
            <AbsoluteFill>
              <Media p={p} style={{ width: "100%", height: "100%", objectFit: "contain" }} />
            </AbsoluteFill>
          </>
        ) : p.pile && p.pile.length >= 1 ? (
          <>
            {p.pile.map((v, i) => (
              <DemiCadre key={i} p={p} cx={v.cx} cy={v.cy} rang={i} muet={i > 0} image={v.image} hfBande={v.hf} libre={v.libre} />
            ))}
            {p.pile.slice(1).map((_, i) => (
              <div key={`l${i}`} style={{ position: "absolute", left: 0, top: ((i + 1) * 1920) / p.pile!.length - 4, width: 1080, height: 8, backgroundColor: "#000" }} />
            ))}
          </>
        ) : (
          <Media p={p} style={plein} />
        )}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
