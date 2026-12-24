import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, OffthreadVideo, random, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { usePolice } from "../police";
import { HAUTEUR, LARGEUR, ZONE_CENTRE_X, ZONE_LARGEUR } from "../regles";
import { styleContour, tailleQuiTient } from "../texte";
import type { Calque } from "../types";
import { Motion } from "./Motion";
import { Reve } from "./Reve";

const ROUGE = "#FF2B2B";
const JAUNE = "#FFE01A";

// ---------- outils communs ----------

const useTemps = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  return { frame, fps, t: frame / fps, reste: durationInFrames - frame };
};
// Disparition rapide sur les 4 dernières images.
const sortie = (reste: number) => {
  const k = interpolate(reste, [0, 4], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return { echelle: 1 - 0.3 * k, opacite: 1 - k };
};
const elastique = (frame: number, fps: number, retard = 0) =>
  spring({ frame: frame - retard, fps, config: { damping: 8, stiffness: 190, mass: 0.7 } });

const cx = (c: Calque) => (c.x != null ? c.x * LARGEUR : ZONE_CENTRE_X);
const cy = (c: Calque, defaut: number) => (c.y != null ? c.y : defaut) * HAUTEUR;

const Centre: React.FC<{ x: number; y: number; transform?: string; opacity?: number; children: React.ReactNode }> = ({ x, y, transform, opacity, children }) => (
  <div style={{ position: "absolute", left: x, top: y, width: 0, height: 0, display: "flex", alignItems: "center", justifyContent: "center", opacity }}>
    <div style={{ transform, display: "flex", flexDirection: "column", alignItems: "center", flexShrink: 0 }}>{children}</div>
  </div>
);

const formater = (n: number) => Math.round(n).toLocaleString("fr-FR").replace(/[  ]/g, " ");

// ---------- texte choc (« 10 000 R$ » qui claque) ----------

const TexteChoc: React.FC<{ c: Calque; police: string; texte?: string; bump?: number; entree?: boolean }> = ({ c, police, texte, bump = 0, entree = true }) => {
  const { frame, reste } = useTemps();
  const { fontFamily, poids, pret } = usePolice(police);
  if (!pret) return null;
  const contenu = texte ?? c.texte ?? "";
  const taille = tailleQuiTient([contenu], fontFamily, poids, c.taille ?? 230, ZONE_LARGEUR - 30);
  const arrivee = entree ? interpolate(frame, [0, 4], [2.4, 1], { easing: Easing.out(Easing.cubic), extrapolateRight: "clamp" }) : 1;
  const apparition = entree ? interpolate(frame, [0, 2], [0, 1], { extrapolateRight: "clamp" }) : 1;
  // petite secousse à l'impact
  const choc = entree && frame >= 4 && frame < 9 ? (random(`c${frame}`) * 2 - 1) * 10 * (1 - (frame - 4) / 5) : 0;
  const s = sortie(reste);
  const rotation = c.rotation ?? -4;
  const sous = c.sousTexte ? tailleQuiTient([c.sousTexte], fontFamily, poids, 80, ZONE_LARGEUR - 30) : 0;
  return (
    <Centre
      x={cx(c) + choc}
      y={cy(c, 0.55)}
      transform={`rotate(${rotation}deg) scale(${arrivee * s.echelle * (1 + bump)})`}
      opacity={apparition * s.opacite}
    >
      <div style={{ fontFamily, fontWeight: poids, fontSize: taille, lineHeight: 1, whiteSpace: "nowrap", ...styleContour(taille, c.couleur ?? ROUGE) }}>{contenu}</div>
      {c.sousTexte ? (
        <div style={{ fontFamily, fontWeight: poids, fontSize: sous, lineHeight: 1.1, whiteSpace: "nowrap", marginTop: 10, ...styleContour(sous, "#FFFFFF") }}>{c.sousTexte}</div>
      ) : null}
    </Centre>
  );
};

// ---------- compteur qui défile ----------

const Compteur: React.FC<{ c: Calque; police: string }> = ({ c, police }) => {
  const { frame, fps, t } = useTemps();
  const defilement = c.defilement ?? 0.8;
  const valeur = interpolate(t, [0.1, defilement], [c.de ?? 0, c.a ?? 0], { easing: Easing.out(Easing.cubic), extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const fin = Math.round(defilement * fps);
  const bump = interpolate(frame, [fin, fin + 2, fin + 7], [0, 0.14, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const entree = elastique(frame, fps);
  // On mesure le texte final pour que la taille ne change pas pendant le défilement.
  const texteFinal = `${c.prefixe ?? ""}${formater(Math.max(Math.abs(c.de ?? 0), Math.abs(c.a ?? 0)))}${c.suffixe ?? ""}`;
  const texte = `${c.prefixe ?? ""}${formater(valeur)}${c.suffixe ?? ""}`;
  return (
    <div style={{ position: "absolute", inset: 0, transform: `scale(${0.6 + 0.4 * entree})`, transformOrigin: `${cx(c)}px ${cy(c, 0.55)}px` }}>
      <TexteMesure c={c} police={police} texte={texte} reference={texteFinal} bump={bump} />
    </div>
  );
};
const TexteMesure: React.FC<{ c: Calque; police: string; texte: string; reference: string; bump: number }> = ({ c, police, texte, reference, bump }) => {
  const { fontFamily, poids, pret } = usePolice(police);
  if (!pret) return null;
  const taille = tailleQuiTient([reference], fontFamily, poids, c.taille ?? 230, ZONE_LARGEUR - 30);
  return <TexteChoc c={{ ...c, taille }} police={police} texte={texte} bump={bump} entree={false} />;
};

// ---------- image / logo qui pop ----------

const MediaCalque: React.FC<{ c: Calque; style: React.CSSProperties }> = ({ c, style }) =>
  !c.src ? null : c.estImage ? <Img src={staticFile(c.src)} style={style} /> : <OffthreadVideo src={staticFile(c.src)} muted style={style} />;

const ImagePop: React.FC<{ c: Calque }> = ({ c }) => {
  const { frame, fps, reste } = useTemps();
  const e = elastique(frame, fps);
  const s = sortie(reste);
  const largeur = c.largeur ?? 440;
  if (c.chute) {
    // tombe du haut de l'image, rebondit, se tasse un peu à l'impact
    const k = spring({ frame, fps, config: { damping: 9, stiffness: 170, mass: 0.8 } });
    const dy = (1 - k) * -(cy(c, 0.3) + 400);
    const tasse = interpolate(frame, [5, 7, 11], [1, 0.82, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    return (
      <Centre x={cx(c)} y={cy(c, 0.3) + dy} transform={`rotate(${(c.rotation ?? 0) + (1 - k) * 18}deg) scale(${s.echelle}, ${s.echelle * tasse})`} opacity={s.opacite}>
        <MediaCalque c={c} style={{ width: largeur, height: "auto", filter: "drop-shadow(0 14px 18px rgba(0,0,0,0.55))" }} />
      </Centre>
    );
  }
  return (
    <Centre x={cx(c)} y={cy(c, 0.3)} transform={`rotate(${(c.rotation ?? 0) + (1 - e) * -25}deg) scale(${e * s.echelle})`} opacity={s.opacite}>
      <MediaCalque c={c} style={{ width: largeur, height: "auto", filter: "drop-shadow(0 14px 18px rgba(0,0,0,0.55))" }} />
    </Centre>
  );
};

// ---------- carte barrée (« CS », « VALO ») ----------

const Barre: React.FC<{ c: Calque; police: string }> = ({ c, police }) => {
  const { frame, fps, t, reste } = useTemps();
  const { fontFamily, poids, pret } = usePolice(police);
  if (!pret) return null;
  const e = elastique(frame, fps);
  const s = sortie(reste);
  const w = c.largeur ?? 600;
  const h = Math.round(w * 0.72);
  const a = c.barreA ?? 0.35;
  const trait = 0.14;
  const k1 = interpolate(t, [a, a + trait], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const k2 = interpolate(t, [a + trait, a + 2 * trait], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const barre = c.forme === "barre";
  const fini = t >= a + (barre ? trait : 2 * trait);
  const choc = t >= a && t < a + 0.3 ? (random(`b${frame}`) * 2 - 1) * 14 * (1 - (t - a) / 0.3) : 0;
  const tailleTexte = c.texte ? tailleQuiTient([c.texte], fontFamily, poids, 240, w - 80) : 0;
  const tailleLegende = c.sousTexte ? tailleQuiTient([c.sousTexte], fontFamily, poids, 72, w) : 0;
  const m = 40; // marge des traits
  const longueur = Math.hypot(w - 2 * m, h - 2 * m);
  const rouge = c.couleur ?? ROUGE;
  return (
    <Centre x={cx(c) + choc} y={cy(c, 0.5)} transform={`rotate(${c.rotation ?? -3}deg) scale(${(0.5 + 0.5 * e) * s.echelle})`} opacity={Math.min(1, e * 2) * s.opacite}>
      <div style={{ position: "relative", width: w, height: h, borderRadius: 40, overflow: "hidden", background: "linear-gradient(160deg,#2a2f3a,#111318)", border: "12px solid #fff", boxShadow: "0 22px 40px rgba(0,0,0,0.6)" }}>
        {c.src ? <MediaCalque c={c} style={{ width: "100%", height: "100%", objectFit: "cover" }} /> : null}
        {c.texte ? (
          <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center", fontFamily, fontWeight: poids, fontSize: tailleTexte, whiteSpace: "nowrap", ...styleContour(tailleTexte, "#FFFFFF") }}>
            {c.texte}
          </div>
        ) : null}
        <div style={{ position: "absolute", inset: 0, background: "rgba(0,0,0,0.35)", opacity: fini ? 1 : 0 }} />
        <svg width={w} height={h} style={{ position: "absolute", left: -12, top: -12, overflow: "visible" }}>
          {[
            { x1: m, y1: h - m, x2: w - m, y2: m, k: k1 },
            ...(barre ? [] : [{ x1: m, y1: m, x2: w - m, y2: h - m, k: k2 }]),
          ].map((l, i) => (
            <g key={i}>
              <line {...l} stroke="#000" strokeWidth={50} strokeLinecap="round" strokeDasharray={longueur} strokeDashoffset={longueur * (1 - l.k)} />
              <line {...l} stroke={rouge} strokeWidth={34} strokeLinecap="round" strokeDasharray={longueur} strokeDashoffset={longueur * (1 - l.k)} />
            </g>
          ))}
        </svg>
      </div>
      {c.sousTexte ? (
        <div style={{ marginTop: 26, fontFamily, fontWeight: poids, fontSize: tailleLegende, whiteSpace: "nowrap", ...styleContour(tailleLegende, "#FFFFFF") }}>{c.sousTexte}</div>
      ) : null}
    </Centre>
  );
};

// ---------- flèche rouge ----------

const Fleche: React.FC<{ c: Calque }> = ({ c }) => {
  const { frame, fps, t, reste } = useTemps();
  const s = sortie(reste);
  const L = c.taille ?? 300; // longueur
  const angle = c.angle ?? 90; // direction pointée : 0 = droite, 90 = bas
  const arrivee = interpolate(frame, [0, 5], [1, 0], { easing: Easing.out(Easing.cubic), extrapolateRight: "clamp" });
  const va = Math.sin(Math.max(0, t - 5 / fps) * Math.PI * 2 * 2.2) * 22;
  const recul = arrivee * 220 + va; // distance de la pointe à la cible, le long de la direction
  const rad = (angle * Math.PI) / 180;
  const x = cx(c) - Math.cos(rad) * recul;
  const y = cy(c, 0.5) - Math.sin(rad) * recul;
  const e = L * 0.32; // épaisseur du corps
  const tete = L * 0.42;
  const points = `0,0 ${-tete},${-tete * 0.85} ${-tete},${-e / 2} ${-L},${-e / 2} ${-L},${e / 2} ${-tete},${e / 2} ${-tete},${tete * 0.85}`;
  return (
    <div style={{ position: "absolute", left: x, top: y, opacity: s.opacite * interpolate(frame, [0, 2], [0, 1], { extrapolateRight: "clamp" }) }}>
      <svg width={1} height={1} style={{ overflow: "visible", transform: `rotate(${angle}deg) scale(${s.echelle})`, transformOrigin: "0 0", filter: "drop-shadow(0 10px 10px rgba(0,0,0,0.5))" }}>
        <polygon points={points} fill={c.couleur ?? ROUGE} stroke="#000" strokeWidth={14} strokeLinejoin="round" />
      </svg>
    </div>
  );
};

// ---------- faux commentaire TikTok ----------

const Commentaire: React.FC<{ c: Calque }> = ({ c }) => {
  const { frame, fps, t, reste } = useTemps();
  const e = elastique(frame, fps);
  const s = sortie(reste);
  const texte = c.texte ?? "TESTEUR";
  const debutFrappe = 0.25;
  const n = Math.floor(interpolate(t, [debutFrappe, debutFrappe + 0.06 * texte.length], [0, texte.length], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }));
  const curseur = Math.floor(t * 3) % 2 === 0 && n < texte.length;
  const w = c.largeur ?? 740;
  const coeur = t > debutFrappe + 0.06 * texte.length + 0.25;
  const battement = coeur ? interpolate(t - (debutFrappe + 0.06 * texte.length + 0.25), [0, 0.1, 0.25], [0.6, 1.3, 1], { extrapolateRight: "clamp" }) : 1;
  return (
    <Centre x={cx(c)} y={cy(c, 0.6)} transform={`scale(${(0.4 + 0.6 * e) * s.echelle})`} opacity={Math.min(1, e * 2) * s.opacite}>
      <div style={{ width: w, boxSizing: "border-box", background: "#fff", borderRadius: 34, padding: "28px 30px", display: "flex", alignItems: "center", gap: 24, boxShadow: "0 20px 40px rgba(0,0,0,0.5)", fontFamily: "Helvetica, Arial, sans-serif" }}>
        <div style={{ width: 96, height: 96, borderRadius: 48, background: "linear-gradient(135deg,#25F4EE,#FE2C55)", flexShrink: 0 }} />
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ color: "#8a8b91", fontSize: 38, fontWeight: 700 }}>{c.pseudo ?? "toi"}</div>
          <div style={{ color: "#111", fontSize: c.taille ?? 66, fontWeight: 900, letterSpacing: 1, whiteSpace: "nowrap" }}>
            {texte.slice(0, n)}
            <span style={{ opacity: curseur ? 1 : 0, color: "#FE2C55" }}>|</span>
          </div>
        </div>
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", transform: `scale(${battement})` }}>
          <svg width={64} height={58} viewBox="0 0 24 22">
            <path d="M12 21s-8.5-5.6-10.6-10.3C-0.2 6.9 2.3 2 6.6 2c2.4 0 4.1 1.4 5.4 3.2C13.3 3.4 15 2 17.4 2c4.3 0 6.8 4.9 5.2 8.7C20.5 15.4 12 21 12 21z" fill={coeur ? "#FE2C55" : "none"} stroke={coeur ? "#FE2C55" : "#8a8b91"} strokeWidth={2} />
          </svg>
        </div>
      </div>
      <div style={{ alignSelf: "flex-start", marginTop: 18, marginLeft: 20, display: "flex", alignItems: "center", gap: 14, background: "rgba(0,0,0,0.55)", borderRadius: 40, padding: "12px 26px" }}>
        <svg width={50} height={50} viewBox="0 0 24 24">
          <path d="M12 3C6.5 3 2 6.6 2 11c0 2.3 1.2 4.4 3.2 5.9L4.5 21l4.4-2.4c1 .3 2 .4 3.1.4 5.5 0 10-3.6 10-8s-4.5-8-10-8z" fill="#fff" />
          <circle cx="8" cy="11" r="1.3" fill="#111" />
          <circle cx="12" cy="11" r="1.3" fill="#111" />
          <circle cx="16" cy="11" r="1.3" fill="#111" />
        </svg>
        <span style={{ color: "#fff", fontSize: 38, fontWeight: 800, fontFamily: "Helvetica, Arial, sans-serif" }}>{c.sousTexte ?? "Commenter"}</span>
      </div>
    </Centre>
  );
};

// ---------- badge « TESTEUR » ----------

const Badge: React.FC<{ c: Calque; police: string }> = ({ c, police }) => {
  const { frame, fps, t, reste } = useTemps();
  const { fontFamily, poids, pret } = usePolice(police);
  if (!pret) return null;
  const e = elastique(frame, fps);
  const s = sortie(reste);
  const d = c.largeur ?? 420;
  const fond = c.couleur ?? JAUNE;
  const texte = c.texte ?? "TESTEUR";
  const tailleTexte = tailleQuiTient([texte], fontFamily, poids, 110, d + 140);
  const reflet = interpolate(t, [0.35, 0.85], [-1.2, 1.2], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <Centre x={cx(c)} y={cy(c, 0.5)} transform={`rotate(${(1 - e) * 30}deg) scale(${e * s.echelle})`} opacity={s.opacite}>
      <div style={{ position: "relative", width: d, height: d }}>
        <div
          style={{
            position: "absolute",
            inset: -d * 0.45,
            borderRadius: "50%",
            background: `repeating-conic-gradient(from ${t * 40}deg, ${fond}55 0deg 10deg, transparent 10deg 24deg)`,
            maskImage: "radial-gradient(circle, #000 35%, transparent 70%)",
            WebkitMaskImage: "radial-gradient(circle, #000 35%, transparent 70%)",
          }}
        />
        <div style={{ position: "absolute", inset: 0, borderRadius: "50%", background: `radial-gradient(circle at 35% 30%, #fff8c4, ${fond} 45%, #c98a00)`, border: "16px solid #000", boxShadow: "0 18px 30px rgba(0,0,0,0.55), inset 0 -16px 0 rgba(0,0,0,0.18)", overflow: "hidden" }}>
          <div style={{ position: "absolute", top: 0, bottom: 0, width: "40%", left: `${30 + reflet * 60}%`, background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.85), transparent)", transform: "skewX(-20deg)" }} />
        </div>
        <svg viewBox="0 0 24 24" width={d * 0.55} height={d * 0.55} style={{ position: "absolute", left: d * 0.225, top: d * 0.19 }}>
          <path d="M12 1.8l3.1 6.6 7.1.8-5.3 4.9 1.5 7.1L12 17.6 5.6 21.2l1.5-7.1L1.8 9.2l7.1-.8z" fill="#fff" stroke="#000" strokeWidth={1.4} strokeLinejoin="round" />
        </svg>
      </div>
      <div style={{ marginTop: -d * 0.12, background: ROUGE, border: "12px solid #000", borderRadius: 24, padding: "4px 36px", transform: "rotate(-3deg)", fontFamily, fontWeight: poids, fontSize: tailleTexte, lineHeight: 1.15, whiteSpace: "nowrap", ...styleContour(tailleTexte * 0.6, "#FFFFFF"), textShadow: "none" }}>
        {texte}
      </div>
    </Centre>
  );
};

// ---------- faux bouton « s'abonner » ----------

const Abonne: React.FC<{ c: Calque }> = ({ c }) => {
  const { frame, fps, t, reste } = useTemps();
  const e = elastique(frame, fps);
  const s = sortie(reste);
  const d = c.largeur ?? 300;
  const clic = t > 0.6;
  const appui = interpolate(t, [0.55, 0.62, 0.75], [1, 0.8, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <Centre x={cx(c)} y={cy(c, 0.5)} transform={`scale(${e * s.echelle})`} opacity={s.opacite}>
      <div style={{ position: "relative", width: d, height: d }}>
        <div style={{ position: "absolute", inset: 0, borderRadius: "50%", overflow: "hidden", border: "10px solid #fff", boxShadow: "0 16px 30px rgba(0,0,0,0.55)", background: "linear-gradient(135deg,#1FE6FF,#B44DFF)" }}>
          {c.src ? <MediaCalque c={c} style={{ width: "100%", height: "100%", objectFit: "cover" }} /> : null}
        </div>
        <div style={{ position: "absolute", left: d / 2 - d * 0.17, bottom: -d * 0.15, width: d * 0.34, height: d * 0.34, borderRadius: "50%", background: clic ? "#fff" : "#FE2C55", display: "flex", alignItems: "center", justifyContent: "center", transform: `scale(${appui})`, boxShadow: "0 6px 12px rgba(0,0,0,0.4)" }}>
          <svg viewBox="0 0 24 24" width={d * 0.22} height={d * 0.22}>
            {clic ? <path d="M4 12.5l5 5L20 6.5" stroke="#FE2C55" strokeWidth={3.6} fill="none" strokeLinecap="round" strokeLinejoin="round" /> : <path d="M12 4v16M4 12h16" stroke="#fff" strokeWidth={3.6} strokeLinecap="round" />}
          </svg>
        </div>
      </div>
    </Centre>
  );
};

// ---------- « je l'ai jetée » : l'image plein écran se réduit, se froisse en boule et tombe dans une poubelle ----------

const Poubelle: React.FC<{ x: number; y: number; w: number; e: number; secoue: number; couvercle: number }> = ({ x, y, w, e, secoue, couvercle }) => {
  const h = w * 1.15;
  return (
    <div style={{ position: "absolute", left: x - w / 2, top: y - h / 2, width: w, height: h, transform: `translateY(${(1 - e) * 500}px) rotate(${secoue}deg)`, transformOrigin: "50% 100%", filter: "drop-shadow(0 18px 20px rgba(0,0,0,0.6))" }}>
      <svg viewBox="0 0 100 115" width={w} height={h} style={{ overflow: "visible" }}>
        <g transform={`rotate(${-couvercle} 8 22)`}>
          <rect x={4} y={14} width={92} height={12} rx={4} fill="#5c6b7a" stroke="#111" strokeWidth={3} />
          <rect x={38} y={6} width={24} height={9} rx={3} fill="#5c6b7a" stroke="#111" strokeWidth={3} />
        </g>
        <path d="M10 28 L90 28 L82 112 L18 112 Z" fill="#7d8c9b" stroke="#111" strokeWidth={3} strokeLinejoin="round" />
        {[30, 50, 70].map((xx) => (
          <line key={xx} x1={xx} y1={38} x2={xx + (xx - 50) * 0.12} y2={102} stroke="#56636f" strokeWidth={6} strokeLinecap="round" />
        ))}
      </svg>
    </div>
  );
};

const Jeter: React.FC<{ c: Calque }> = ({ c }) => {
  const { frame, fps, reste } = useTemps();
  const { durationInFrames } = useVideoConfig();
  const u = frame / Math.max(1, durationInFrames - 1);
  const k = (a: number, b: number, ease = Easing.inOut(Easing.cubic)) => interpolate(u, [a, b], [0, 1], { easing: ease, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const reduit = k(0.04, 0.22); // plein écran → carte
  const froisse = k(0.22, 0.38); // carte → boule
  const vol = k(0.38, 0.8, Easing.in(Easing.quad)); // boule → poubelle
  const binX = cx(c);
  const binY = cy(c, 0.7);
  const binW = c.largeur ?? 440;
  const cibleY = binY - binW * 0.35;
  // position du centre de l'image
  const x0 = LARGEUR / 2, y0 = HAUTEUR / 2;
  const xc = x0 + (binX - x0) * 0.1 * reduit; // carte légèrement décalée
  const yc = y0 + 40 * reduit;
  const x = xc + (binX - xc) * vol;
  const arc = -Math.sin(vol * Math.PI) * 160;
  const y = yc + (cibleY - yc) * vol + arc;
  const echelleCarte = 1 - 0.64 * reduit;
  const sx = echelleCarte * (1 - 0.62 * froisse) * (1 - 0.3 * vol);
  const sy = echelleCarte * (1 - 0.7 * froisse) * (1 - 0.3 * vol);
  const rot = -7 * reduit + 35 * froisse + 540 * vol;
  const rayon = 30 * reduit + 900 * froisse;
  const bord = 34 * reduit;
  const visible = u < 0.82;
  const e = elastique(frame, fps, Math.round(0.06 * durationInFrames));
  const choc = k(0.8, 1, Easing.linear);
  const secoue = u > 0.8 ? Math.sin(choc * Math.PI * 4) * 9 * (1 - choc) : 0;
  const couvercle = interpolate(u, [0.15, 0.3, 0.8, 0.88], [0, 55, 55, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const s = sortie(reste);
  return (
    <AbsoluteFill style={{ opacity: s.opacite }}>
      <Poubelle x={binX} y={binY} w={binW} e={e} secoue={secoue} couvercle={couvercle} />
      {visible ? (
        <div
          style={{
            position: "absolute",
            left: x - LARGEUR / 2,
            top: y - HAUTEUR / 2,
            width: LARGEUR,
            height: HAUTEUR,
            transform: `rotate(${rot}deg) scale(${sx}, ${sy})`,
            borderRadius: rayon,
            overflow: "hidden",
            boxSizing: "border-box",
            border: `${bord}px solid #fff`,
            boxShadow: reduit > 0 ? "0 30px 60px rgba(0,0,0,0.6)" : "none",
            filter: `brightness(${1 - 0.25 * froisse}) contrast(${1 + 0.3 * froisse})`,
          }}
        >
          <MediaCalque c={c} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          <div style={{ position: "absolute", inset: 0, opacity: froisse, background: "repeating-linear-gradient(35deg, rgba(0,0,0,0.28) 0 60px, rgba(255,255,255,0.22) 60px 120px), repeating-linear-gradient(-50deg, rgba(0,0,0,0.22) 0 80px, rgba(255,255,255,0.18) 80px 150px), radial-gradient(circle at 35% 30%, rgba(255,255,255,0.35), rgba(0,0,0,0.55) 75%)" }} />
        </div>
      ) : null}
    </AbsoluteFill>
  );
};


// ---------- étiquette avec un trait (« Motte castrale ») : un point sur l'objet, un trait, une boîte avec le nom ----------

const Etiquette: React.FC<{ c: Calque; police: string }> = ({ c, police }) => {
  const { frame, fps, t, reste } = useTemps();
  const { durationInFrames } = useVideoConfig();
  const { fontFamily, poids, pret } = usePolice(police);
  if (!pret) return null;
  const s = sortie(reste);
  const bx = cx(c);
  const by = cy(c, 0.45);
  const u = durationInFrames > 1 ? frame / (durationInFrames - 1) : 0;
  const v0 = c.vers ?? [0.5, 0.6];
  const v1 = c.versFin ?? v0;
  const px = (v0[0] + (v1[0] - v0[0]) * u) * LARGEUR;
  const py = (v0[1] + (v1[1] - v0[1]) * u) * HAUTEUR;
  const point = elastique(frame, fps);
  const trace = interpolate(t, [0.06, 0.22], [0, 1], { easing: Easing.out(Easing.cubic), extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const boite = elastique(frame, fps, Math.round(0.18 * fps));
  const taille = tailleQuiTient([c.texte ?? ""], fontFamily, poids, c.taille ?? 100, ZONE_LARGEUR - 80);
  const fond = c.couleur ?? "#FFFFFF";
  const rgb = /^#([0-9a-f]{6})$/i.test(fond) ? [1, 3, 5].map((i) => parseInt(fond.slice(i, i + 2), 16)) : [255, 255, 255];
  const sombre = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2] < 140;
  // le trait part du bord de la boîte le plus proche du point (à peu près : on vise le centre, la boîte le couvre)
  const ex = bx + (px - bx) * trace;
  const ey = by + (py - by) * trace;
  return (
    <AbsoluteFill style={{ opacity: s.opacite }}>
      <svg width={LARGEUR} height={HAUTEUR} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
        <line x1={bx} y1={by} x2={ex} y2={ey} stroke="#000" strokeWidth={17} strokeLinecap="round" />
        <line x1={bx} y1={by} x2={ex} y2={ey} stroke="#fff" strokeWidth={8} strokeLinecap="round" />
        <circle cx={px} cy={py} r={17 * point} fill="#fff" stroke="#000" strokeWidth={7} />
      </svg>
      <Centre x={bx} y={by} transform={`rotate(${c.rotation ?? -2}deg) scale(${boite * s.echelle})`}>
        {c.sansFond ? (
          // règle n° 1 du studio (30/10) : l'écriture seule, avec un contour ; couleur = celle du texte
          <div style={{ fontFamily, fontWeight: poids, fontSize: taille, lineHeight: 1.05, whiteSpace: "nowrap", ...styleContour(taille, c.couleur ?? "#FFFFFF") }}>
            {c.texte}
          </div>
        ) : (
          <div style={{ background: fond, border: "9px solid #000", borderRadius: 26, padding: "14px 34px 8px", boxShadow: "0 14px 24px rgba(0,0,0,0.45)", fontFamily, fontWeight: poids, fontSize: taille, lineHeight: 1.05, whiteSpace: "nowrap", color: sombre ? "#fff" : "#111" }}>
            {c.texte}
          </div>
        )}
        {c.sousTexte ? (
          <div style={{ marginTop: 10, fontFamily, fontWeight: poids, fontSize: Math.round(taille * 0.5), whiteSpace: "nowrap", ...styleContour(Math.round(taille * 0.5), "#FFFFFF") }}>{c.sousTexte}</div>
        ) : null}
      </Centre>
    </AbsoluteFill>
  );
};

// ---------- afficheur (vitesse, sauts) : une boîte avec un libellé et un chiffre qui défile ; peut se fissurer et exploser ----------

const valeurA = (valeurs: [number, number][], t: number) => {
  if (t <= valeurs[0][0]) return valeurs[0][1];
  for (let i = 0; i < valeurs.length - 1; i++) {
    const [ta, va] = valeurs[i];
    const [tb, vb] = valeurs[i + 1];
    if (t <= tb) return tb - ta < 1e-3 ? vb : va + (vb - va) * Easing.out(Easing.quad)((t - ta) / (tb - ta));
  }
  return valeurs[valeurs.length - 1][1];
};

const Hud: React.FC<{ c: Calque; police: string }> = ({ c, police }) => {
  const { frame, fps, t, reste } = useTemps();
  const { fontFamily, poids, pret } = usePolice(police);
  if (!pret) return null;
  const s = sortie(reste);
  const e = elastique(frame, fps);
  const valeurs = c.valeurs ?? [[0, 0]];
  const v = Math.round(valeurA(valeurs, t));
  // petit rebond à chaque clé franchie
  let bump = 0;
  for (const [tk] of valeurs.slice(1)) {
    const d = t - tk;
    if (d >= 0 && d < 0.25) bump = Math.max(bump, interpolate(d, [0, 0.06, 0.25], [0, 0.18, 0]));
  }
  const taille = c.taille ?? 120;
  const maxi = Math.max(...valeurs.map((x) => Math.abs(x[1])));
  const largeurChiffre = Math.max(2, String(Math.round(maxi)).length) * taille * 0.62;
  const couleurChiffre = c.couleur ?? "#FFFFFF";
  const fissure = c.fissure != null ? interpolate(t, [c.fissure, (c.explose ?? c.fissure + 0.6) - 0.05], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 0;
  const explose = c.explose != null && t >= c.explose;
  const tremble = fissure > 0 && !explose ? (random(`h${frame}`) * 2 - 1) * 10 * fissure : 0;
  const W = largeurChiffre + 90;
  const Hh = taille * 1.55;
  if (explose) {
    // éclats qui volent
    const d = t - (c.explose ?? 0);
    if (d > 0.7) return null;
    const eclats = Array.from({ length: 14 }, (_, i) => i);
    return (
      <AbsoluteFill>
        {eclats.map((i) => {
          const ang = random(`a${i}`) * Math.PI * 2;
          const vit = 700 + random(`v${i}`) * 900;
          const x = cx(c) + Math.cos(ang) * vit * d;
          const y = cy(c, 0.18) + Math.sin(ang) * vit * d + 1400 * d * d;
          const tl = 40 + random(`s${i}`) * 70;
          return <div key={i} style={{ position: "absolute", left: x - tl / 2, top: y - tl / 2, width: tl, height: tl * 0.7, background: i % 3 === 0 ? couleurChiffre : "#1d2230", border: "5px solid #000", transform: `rotate(${d * 900 * (random(`r${i}`) - 0.5)}deg)`, opacity: 1 - d / 0.7 }} />;
        })}
        <div style={{ position: "absolute", left: cx(c) - 260 * (1 + d * 3), top: cy(c, 0.18) - 260 * (1 + d * 3), width: 520 * (1 + d * 3), height: 520 * (1 + d * 3), borderRadius: "50%", background: "radial-gradient(circle, rgba(255,255,255,0.95), rgba(255,220,80,0.6) 40%, transparent 70%)", opacity: Math.max(0, 1 - d / 0.3) }} />
      </AbsoluteFill>
    );
  }
  return (
    <Centre x={cx(c) + tremble} y={cy(c, 0.18)} transform={`scale(${(0.5 + 0.5 * e) * s.echelle * (1 + bump)}) rotate(${c.rotation ?? 0}deg)`} opacity={Math.min(1, e * 2) * s.opacite}>
      <div style={{ position: "relative", width: W, height: Hh, background: "linear-gradient(180deg,#2b3142,#151925)", border: "9px solid #000", borderRadius: 30, boxShadow: "0 14px 26px rgba(0,0,0,0.5), inset 0 0 0 5px rgba(255,255,255,0.18)", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", overflow: "hidden" }}>
        {c.texte ? <div style={{ fontFamily, fontWeight: poids, fontSize: taille * 0.3, color: "#9fb3d9", letterSpacing: 3, lineHeight: 1, marginTop: 6 }}>{c.texte}</div> : null}
        <div style={{ fontFamily, fontWeight: poids, fontSize: taille, lineHeight: 1, marginTop: 4, ...styleContour(taille * 0.5, couleurChiffre), fontVariantNumeric: "tabular-nums" }}>
          {`${c.prefixe ?? ""}${formater(v)}${c.suffixe ?? ""}`}
        </div>
        {fissure > 0 ? (
          <svg viewBox="0 0 100 60" preserveAspectRatio="none" width={W} height={Hh} style={{ position: "absolute", left: 0, top: 0 }}>
            {[
              "M50 0 L46 14 L54 22 L44 34 L52 46 L47 60",
              "M46 14 L30 10 L18 20 L4 16",
              "M54 22 L70 18 L82 28 L98 24",
              "M44 34 L28 40 L12 52",
              "M52 46 L68 44 L86 56",
            ].map((d, i) => {
              const k = interpolate(fissure, [i * 0.15, i * 0.15 + 0.35], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
              return <path key={i} d={d} fill="none" stroke="#fff" strokeWidth={1.6} strokeDasharray={140} strokeDashoffset={140 * (1 - k)} vectorEffect="non-scaling-stroke" style={{ strokeWidth: 6 }} />;
            })}
          </svg>
        ) : null}
      </div>
    </Centre>
  );
};

// ---------- « +3 », « +10 » qui s'envolent ----------

const Envol: React.FC<{ c: Calque; police: string }> = ({ c, police }) => {
  const { frame, fps, t } = useTemps();
  const { durationInFrames } = useVideoConfig();
  const { fontFamily, poids, pret } = usePolice(police);
  if (!pret) return null;
  const duree = durationInFrames / fps;
  const e = elastique(frame, fps);
  const monte = (c.monte ?? 260) * Easing.out(Easing.quad)(Math.min(1, t / duree));
  const opacite = interpolate(t, [duree * 0.65, duree], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const taille = c.taille ?? 130;
  return (
    <Centre x={cx(c)} y={cy(c, 0.5) - monte} transform={`rotate(${c.rotation ?? -6}deg) scale(${0.3 + 0.7 * e})`} opacity={opacite}>
      <div style={{ fontFamily, fontWeight: poids, fontSize: taille, lineHeight: 1, whiteSpace: "nowrap", ...styleContour(taille, c.couleur ?? "#4BE34B") }}>{c.texte}</div>
    </Centre>
  );
};

// ---------- aiguillage ----------

// ---------- accroche (la phrase qui dit ce qui se passe, 2-3 s au début d'un clip) ----------
// texte : lignes séparées par « \n » ; mots entre *étoiles* en orange. Pop élastique, reste, disparaît vite.
const ORANGE = "#FF8A1F";
const Accroche: React.FC<{ c: Calque; police: string }> = ({ c, police }) => {
  const { frame, fps, reste } = useTemps();
  const { fontFamily, poids, pret } = usePolice(police);
  if (!pret) return null;
  const lignes = (c.texte ?? "").split("\n");
  const propres = lignes.map((l) => l.replace(/\*/g, ""));
  const taille = tailleQuiTient(propres, fontFamily, poids, c.taille ?? 96, ZONE_LARGEUR - 40);
  const entree = elastique(frame, fps);
  const s = sortie(reste);
  return (
    <Centre x={cx(c)} y={cy(c, 0.65)} transform={`scale(${(0.5 + 0.5 * entree) * s.echelle})`} opacity={Math.min(1, frame / 2) * s.opacite}>
      {lignes.map((l, k) => (
        <div key={k} style={{ fontFamily, fontWeight: poids, fontSize: taille, lineHeight: 1.08, whiteSpace: "nowrap", textAlign: "center" }}>
          {l.split(/(\*[^*]+\*)/).filter(Boolean).map((morceau, j) => {
            const fort = morceau.startsWith("*") && morceau.endsWith("*");
            return (
              <span key={j} style={styleContour(taille, fort ? ORANGE : c.couleur ?? "#FFFFFF")}>
                {fort ? morceau.slice(1, -1) : morceau}
              </span>
            );
          })}
        </div>
      ))}
    </Centre>
  );
};

// ---------- légende (le contexte, 5 s au début, en bas) ----------
// l'accroche qui disparaît au bout de 3 s, « c'est criminel » ; il faut une phrase
// de contexte tout le temps, en bas, dans une autre police que les sous-titres, « en mode caption ».
// Texte noir sur un cartouche blanc arrondi ; *mots* en orange. c.y = bas du cartouche (fraction de la hauteur).
const Legende: React.FC<{ c: Calque }> = ({ c }) => {
  const { frame, reste } = useTemps();
  const { fontFamily, poids, pret } = usePolice("Montserrat Bold");
  if (!pret) return null;
  const apparition = interpolate(frame, [0, 6], [0, 1], { extrapolateRight: "clamp" }) * interpolate(reste, [0, 6], [0, 1], { extrapolateRight: "clamp" });
  const taille = c.taille ?? 58;
  return (
    <div style={{ position: "absolute", left: 0, width: LARGEUR, bottom: HAUTEUR * (1 - (c.y ?? 0.71)), display: "flex", justifyContent: "center", opacity: apparition }}>
      <div style={{ maxWidth: ZONE_LARGEUR - 40, background: "#FFFFFF", color: "#111111", borderRadius: 22, padding: "16px 28px", fontFamily, fontWeight: poids, fontSize: taille, lineHeight: 1.22, textAlign: "center", boxShadow: "0 6px 24px rgba(0,0,0,0.35)" }}>
        {(c.texte ?? "").split(/(\*[^*]+\*)/).filter(Boolean).map((m, j) =>
          m.startsWith("*") && m.endsWith("*") ? <span key={j} style={{ color: ORANGE }}>{m.slice(1, -1)}</span> : <span key={j}>{m}</span>,
        )}
      </div>
    </div>
  );
};

export const CalqueVue: React.FC<{ c: Calque; police: string }> = ({ c, police }) => {
  switch (c.type) {
    case "texte":
      return <TexteChoc c={c} police={police} />;
    case "compteur":
      return <Compteur c={c} police={police} />;
    case "image":
      return <ImagePop c={c} />;
    case "barre":
      return <Barre c={c} police={police} />;
    case "fleche":
      return <Fleche c={c} />;
    case "commentaire":
      return <Commentaire c={c} />;
    case "badge":
      return <Badge c={c} police={police} />;
    case "abonne":
      return <Abonne c={c} />;
    case "reve":
      return <Reve c={c} />;
    case "jeter":
      return <Jeter c={c} />;
    case "etiquette":
      return <Etiquette c={c} police={police} />;
    case "hud":
      return <Hud c={c} police={police} />;
    case "envol":
      return <Envol c={c} police={police} />;
    case "accroche":
      return <Accroche c={c} police={police} />;
    case "legende":
      return <Legende c={c} />;
    case "motion":
      return <Motion c={c} police={police} />;
    default:
      return null;
  }
};

export const CalqueAbsolu: React.FC<{ children: React.ReactNode }> = ({ children }) => <AbsoluteFill style={{ pointerEvents: "none" }}>{children}</AbsoluteFill>;
