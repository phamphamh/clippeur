import React from "react";
import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { usePolice } from "../police";
import { LARGEUR, ZONE_CENTRE_X, ZONE_LARGEUR } from "../regles";
import { styleContour, tailleQuiTient } from "../texte";
import type { Calque } from "../types";

// Scènes de motion design plein écran (calque "motion"), au même style pour toutes les campagnes :
// fond nuit, grille discrète, accent orange (celui des sous-titres), rouge pour le danger.
// Le dessin occupe le HAUT de l'image (y 250 → 820) : les sous-titres restent au milieu (y ≈ 960),
// une étiquette peut aller en bas (y ≈ 1200). Une scène = quelques champs, voir README (« motion »).

const ORANGE = "#FF8A1F";
const ROUGE = "#FF3B3B";
const BLANC = "#FFFFFF";
const GRIS = "#8A93B8";
const HAUT = 250;
const BAS_DESSIN = 820;

const useT = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  return { frame, fps, t: frame / fps, reste: durationInFrames - frame };
};
const ressort = (frame: number, fps: number, retard = 0, dur = false) =>
  spring({ frame: frame - retard, fps, config: dur ? { damping: 14, stiffness: 220 } : { damping: 9, stiffness: 180, mass: 0.7 } });
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

// ---------- fond commun ----------

const Fond: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { frame, reste } = useT();
  const entree = interpolate(frame, [0, 6], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const sortie = interpolate(reste, [0, 4], [0, 1], clamp);
  const deriveGrille = (frame * 0.6) % 90;
  return (
    <AbsoluteFill style={{ opacity: Math.min(entree, sortie) }}>
      <AbsoluteFill style={{ background: "radial-gradient(120% 80% at 50% 30%, #1E2546 0%, #0B0E1C 70%)" }} />
      <AbsoluteFill
        style={{
          backgroundImage: "linear-gradient(rgba(255,255,255,0.045) 2px, transparent 2px), linear-gradient(90deg, rgba(255,255,255,0.045) 2px, transparent 2px)",
          backgroundSize: "90px 90px",
          backgroundPosition: `0 ${deriveGrille}px`,
        }}
      />
      <AbsoluteFill style={{ transform: `scale(${0.92 + 0.08 * entree}) translateY(${(1 - entree) * 40}px)` }}>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};

const Texte: React.FC<{ texte: string; x?: number; y: number; taille: number; couleur?: string; police: string; largeur?: number; opacite?: number; echelle?: number }> = ({
  texte, x = ZONE_CENTRE_X, y, taille, couleur = BLANC, police, largeur = ZONE_LARGEUR - 20, opacite = 1, echelle = 1,
}) => {
  const { fontFamily, poids, pret } = usePolice(police);
  if (!pret || !texte) return null;
  const t = tailleQuiTient([texte], fontFamily, poids, taille, largeur);
  return (
    <div style={{ position: "absolute", left: x, top: y, width: 0, height: 0, display: "flex", justifyContent: "center", alignItems: "center", opacity: opacite }}>
      <div style={{ transform: `scale(${echelle})`, fontFamily, fontWeight: poids, fontSize: t, lineHeight: 1, whiteSpace: "nowrap", ...styleContour(t, couleur) }}>{texte}</div>
    </div>
  );
};

// Titre de scène (petit, en haut) + étiquette (en bas, sous les sous-titres).
const Cadre: React.FC<{ c: Calque; police: string; children: React.ReactNode }> = ({ c, police, children }) => {
  const { frame, fps } = useT();
  const e1 = ressort(frame, fps, 2);
  const e2 = ressort(frame, fps, c.etiquetteA != null ? Math.round(c.etiquetteA * fps) : 8);
  return (
    <Fond>
      {c.titre ? <Texte texte={c.titre} y={HAUT + 40} taille={78} couleur={GRIS} police={police} echelle={0.6 + 0.4 * e1} opacite={Math.min(1, e1)} /> : null}
      {children}
      {c.etiquette ? <Texte texte={c.etiquette} y={1180} taille={110} couleur={c.couleur ?? ORANGE} police={police} echelle={0.4 + 0.6 * e2} opacite={Math.min(1, e2 * 2)} /> : null}
    </Fond>
  );
};

// ---------- 1. regle : une frise (âges, années…) avec une zone qui se remplit et un curseur ----------
// de, a : bornes ; zone [x0, x1] remplie en rouge ; curseur [[t, valeur], …] (t depuis le début) ;
// graduations : pas entre deux traits ; suffixe du curseur (« ANS »).
const Regle: React.FC<{ c: Calque; police: string }> = ({ c, police }) => {
  const { frame, fps, t } = useT();
  const de = c.de ?? 0, a = c.a ?? 25;
  const x0 = 130, x1 = LARGEUR - 230; // la règle, dans la zone sûre
  const yR = 640;
  const px = (v: number) => x0 + ((v - de) / (a - de)) * (x1 - x0);
  const trace = interpolate(frame, [3, 14], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const zone = c.zone ?? [de, de];
  const remplit = interpolate(t, [c.zoneA ?? 0.4, (c.zoneA ?? 0.4) + 0.6], [0, 1], { ...clamp, easing: Easing.inOut(Easing.cubic) });
  const cles = c.curseur ?? [];
  let val = cles.length ? cles[0][1] : null;
  for (let k = 1; k < cles.length; k++) {
    if (t >= cles[k - 1][0]) val = interpolate(t, [cles[k - 1][0], cles[k][0]], [cles[k - 1][1], cles[k][1]], { ...clamp, easing: Easing.inOut(Easing.cubic) });
  }
  const pas = c.graduations ?? 5;
  const traits = [];
  for (let v = de; v <= a + 1e-6; v += pas) traits.push(v);
  const eC = ressort(frame, fps, 6);
  // « suit » : la zone rouge va de « de » jusqu'au curseur (la barre baisse avec lui) ;
  // « assombrir » : plus le curseur descend, plus la barre et l'écran deviennent noirs (« c'est grave »).
  const zoneVue: [number, number] = c.suit && val != null ? [de, val] : zone;
  const vals = cles.map((k) => k[1]);
  const gravite = c.assombrir && val != null && vals.length > 1 ? interpolate(val, [Math.min(...vals), vals[0]], [1, 0], clamp) : 0;
  const rouge = `rgb(${Math.round(255 - 205 * gravite)}, ${Math.round(59 - 50 * gravite)}, ${Math.round(59 - 50 * gravite)})`;
  const tremble = gravite > 0.5 ? Math.sin(frame * 2.3) * 6 * (gravite - 0.5) : 0;
  return (
    <Cadre c={c} police={police}>
      <div style={{ position: "absolute", inset: 0, background: `radial-gradient(70% 55% at 50% 35%, transparent 0%, rgba(0,0,0,${0.85 * gravite}) 100%)`, opacity: gravite }} />
      <svg width={LARGEUR} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
        <rect x={x0} y={yR - 26} width={(x1 - x0) * trace} height={52} rx={26} fill="#2A3157" />
        <rect x={px(zoneVue[0]) + tremble} y={yR - 26} width={Math.max(0, (px(zoneVue[1]) - px(zoneVue[0])) * (c.suit ? trace : remplit))} height={52} rx={26} fill={rouge} style={{ filter: `drop-shadow(0 0 ${24 * remplit * (1 - gravite)}px rgba(255,59,59,0.7))` }} />
        {traits.map((v, k) => (
          <g key={k} opacity={trace}>
            <rect x={px(v) - 3} y={yR + 38} width={6} height={34} fill={GRIS} />
          </g>
        ))}
      </svg>
      {traits.map((v, k) => (
        <Texte key={k} texte={`${v}`} x={px(v)} y={yR + 112} taille={54} couleur={GRIS} police={police} opacite={trace} />
      ))}
      {val != null ? (
        <>
          <svg width={LARGEUR} height={1920} style={{ position: "absolute", left: 0, top: 0, opacity: Math.min(1, eC) }}>
            <polygon points={`${px(val) - 30},${yR - 86} ${px(val) + 30},${yR - 86} ${px(val)},${yR - 38}`} fill={BLANC} stroke="#000" strokeWidth={6} />
          </svg>
          <Texte texte={`${Math.round(val)}${c.suffixe ?? ""}`} x={px(val)} y={yR - 180} taille={170} couleur={BLANC} police={police} echelle={0.5 + 0.5 * eC} largeur={420} />
        </>
      ) : null}
      {c.texte ? <Texte texte={c.texte} x={Math.max(x0 + 150, px((zone[0] + zone[1]) / 2))} y={yR + 200} taille={70} couleur={ROUGE} police={police} opacite={remplit} largeur={600} /> : null}
    </Cadre>
  );
};

// ---------- 2. stat : un gros chiffre qui défile, dans un anneau qui se remplit ----------
// de, a, prefixe, suffixe, defilement (s), texte (sous le chiffre), pourcent (remplissage de l'anneau, 0-100).
const Stat: React.FC<{ c: Calque; police: string }> = ({ c, police }) => {
  const { frame, fps, t } = useT();
  const def = c.defilement ?? 0.9;
  const v = interpolate(t, [0.1, def], [c.de ?? 0, c.a ?? 0], { ...clamp, easing: Easing.out(Easing.cubic) });
  const fin = Math.round(def * fps);
  const bump = interpolate(frame, [fin, fin + 3, fin + 9], [0, 0.12, 0], clamp);
  const r = 250, cxs = ZONE_CENTRE_X, cys = 610;
  const p = interpolate(t, [0.1, def], [0, (c.pourcent ?? 100) / 100], { ...clamp, easing: Easing.out(Easing.cubic) });
  const circ = 2 * Math.PI * r;
  const decimales = Math.abs((c.a ?? 0) % 1) > 0 ? 1 : 0;
  const nombre = v.toLocaleString("en-US", { minimumFractionDigits: decimales, maximumFractionDigits: decimales });
  return (
    <Cadre c={c} police={police}>
      <svg width={LARGEUR} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
        <circle cx={cxs} cy={cys} r={r} fill="none" stroke="#2A3157" strokeWidth={34} />
        <circle cx={cxs} cy={cys} r={r} fill="none" stroke={c.couleur ?? ORANGE} strokeWidth={34} strokeLinecap="round"
          strokeDasharray={circ} strokeDashoffset={circ * (1 - p)} transform={`rotate(-90 ${cxs} ${cys})`} />
      </svg>
      <Texte texte={`${c.prefixe ?? ""}${nombre}${c.suffixe ?? ""}`} x={cxs} y={cys - 20} taille={170} police={police} largeur={2 * r - 70} echelle={1 + bump} />
      {c.texte ? <Texte texte={c.texte} x={cxs} y={cys + 95} taille={52} couleur={GRIS} police={police} largeur={2 * r - 90} /> : null}
    </Cadre>
  );
};

// ---------- 3. notifs : un téléphone dont les notifications tombent en rafale ----------
// items : textes des bulles (« ♥ 12 likes »…) ; cadence (s entre deux bulles) ; compteur final (a) en haut de l'écran.
const Coeur: React.FC<{ x: number; y: number; s: number; couleur?: string }> = ({ x, y, s, couleur = ROUGE }) => (
  <path transform={`translate(${x} ${y}) scale(${s})`} d="M0,-6 C-6,-16 -22,-14 -22,0 C-22,12 -8,20 0,28 C8,20 22,12 22,0 C22,-14 6,-16 0,-6 Z" fill={couleur} />
);
const Notifs: React.FC<{ c: Calque; police: string }> = ({ c, police }) => {
  const { frame, fps, t } = useT();
  const { fontFamily, poids, pret } = usePolice(police);
  const items = c.items ?? ["+1 LIKE", "+3 LIKES", "NEW FOLLOWER", "+12 LIKES"];
  const cad = c.cadence ?? 0.35;
  const W = 520, H = 560, X = ZONE_CENTRE_X - W / 2, Y = HAUT + 110;
  const eT = ressort(frame, fps, 0, true);
  const visibles = items.map((_, k) => ({ k, e: ressort(frame, fps, Math.round((0.3 + k * cad) * fps)) })).filter((x) => x.e > 0.01);
  const pulse = 1 + 0.06 * Math.sin(t * 9);
  if (!pret) return null;
  return (
    <Cadre c={c} police={police}>
      <div style={{ position: "absolute", left: X, top: Y, width: W, height: H, transform: `translateY(${(1 - eT) * 300}px)`, borderRadius: 60, background: "#111527", border: "10px solid #3A4270", boxShadow: "0 30px 80px rgba(0,0,0,0.6)", overflow: "hidden" }}>
        <div style={{ position: "absolute", left: W / 2 - 60, top: 16, width: 120, height: 28, borderRadius: 14, background: "#000" }} />
        {visibles.slice(-4).map(({ k, e }, i, arr) => {
          const rang = arr.length - 1 - i; // la plus récente en haut
          const taille = tailleQuiTient([items[k]], fontFamily, poids, 46, W - 150);
          return (
            <div key={k} style={{ position: "absolute", left: 22, top: 64 + rang * 120, width: W - 64, height: 104, borderRadius: 26, background: "rgba(255,255,255,0.95)",
              transform: `scale(${0.6 + 0.4 * e}) translateX(${(1 - Math.min(1, e)) * 80}px)`, opacity: Math.min(1, e * 1.5), display: "flex", alignItems: "center", gap: 18, paddingLeft: 20 }}>
              <svg width={64} height={64}><g transform="translate(32 30)"><Coeur x={0} y={0} s={1.15} /></g></svg>
              <div style={{ fontFamily, fontWeight: poids, fontSize: taille, color: "#111527", whiteSpace: "nowrap" }}>{items[k]}</div>
            </div>
          );
        })}
      </div>
      {c.a != null ? (
        <svg width={LARGEUR} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
          <circle cx={X + W - 10} cy={Y + 10} r={56 * pulse} fill={ROUGE} stroke="#000" strokeWidth={6} />
        </svg>
      ) : null}
      {c.a != null ? <Texte texte={`${Math.min(c.a, Math.round((visibles.length / items.length) * c.a))}`} x={X + W - 10} y={Y + 12} taille={60} police={police} largeur={90} /> : null}
    </Cadre>
  );
};

// ---------- 4. liste : des lignes qui tombent une à une ; « barre » = index de la ligne qu'on raye ----------
const Liste: React.FC<{ c: Calque; police: string }> = ({ c, police }) => {
  const { frame, fps } = useT();
  const items = c.items ?? [];
  const cad = c.cadence ?? 0.45;
  const y0 = HAUT + 200, pasY = Math.min(140, (BAS_DESSIN - y0) / Math.max(1, items.length));
  return (
    <Cadre c={c} police={police}>
      {items.map((txt, k) => {
        const e = ressort(frame, fps, Math.round((0.25 + k * cad) * fps));
        const raye = c.barre === k;
        const trait = raye ? interpolate(frame, [Math.round((0.25 + k * cad + 0.35) * fps), Math.round((0.25 + k * cad + 0.6) * fps)], [0, 1], clamp) : 0;
        return (
          <React.Fragment key={k}>
            <svg width={LARGEUR} height={1920} style={{ position: "absolute", left: 0, top: 0, opacity: Math.min(1, e) }}>
              <circle cx={150} cy={y0 + k * pasY} r={34} fill={raye ? ROUGE : ORANGE} stroke="#000" strokeWidth={6} />
              {raye ? (
                <path d={`M${134},${y0 + k * pasY - 16} L${166},${y0 + k * pasY + 16} M${166},${y0 + k * pasY - 16} L${134},${y0 + k * pasY + 16}`} stroke={BLANC} strokeWidth={9} strokeLinecap="round" />
              ) : (
                <path d={`M${134},${y0 + k * pasY} L${146},${y0 + k * pasY + 13} L${168},${y0 + k * pasY - 14}`} stroke={BLANC} strokeWidth={9} fill="none" strokeLinecap="round" strokeLinejoin="round" />
              )}
            </svg>
            <Texte texte={txt} x={ZONE_CENTRE_X + 70} y={y0 + k * pasY} taille={80} couleur={raye ? GRIS : BLANC} police={police} largeur={ZONE_LARGEUR - 170} echelle={0.6 + 0.4 * e} opacite={Math.min(1, e)} />
            {raye ? (
              <svg width={LARGEUR} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
                <rect x={215} y={y0 + k * pasY - 7} width={(LARGEUR - 380) * trait} height={14} rx={7} fill={ROUGE} />
              </svg>
            ) : null}
          </React.Fragment>
        );
      })}
    </Cadre>
  );
};

// ---------- 5. document : une page de rapport, une ligne surlignée, un tampon qui claque ----------
// texte (la ligne surlignée), tampon (« CONFIDENTIAL »), tamponA (s), titre du document (sousTexte).
const Document: React.FC<{ c: Calque; police: string }> = ({ c, police }) => {
  const { frame, fps, t } = useT();
  const W = 580, H = 540, X = ZONE_CENTRE_X - W / 2, Y = HAUT + 120;
  const e = ressort(frame, fps, 0, true);
  const surligne = interpolate(t, [0.45, 0.85], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const tA = Math.round((c.tamponA ?? 1.0) * fps);
  const tampon = interpolate(frame, [tA, tA + 4], [2.2, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const vu = frame >= tA;
  return (
    <Cadre c={c} police={police}>
      <div style={{ position: "absolute", left: X, top: Y, width: W, height: H, background: "#F4F1E8", borderRadius: 10, boxShadow: "0 30px 80px rgba(0,0,0,0.6)", transform: `rotate(${-3 + 3 * e}deg) translateY(${(1 - e) * 260}px)` }}>
        {c.sousTexte ? <div style={{ position: "absolute", left: 40, top: 34, width: W - 80, height: 34, borderRadius: 6, background: "#1E2546" }} /> : null}
        {[0, 1, 2, 3, 4, 5, 6].map((k) => (
          <div key={k} style={{ position: "absolute", left: 40, top: 110 + k * 58, width: k === 3 ? W - 80 : W - 80 - ((k * 53) % 140), height: 18, borderRadius: 9, background: "#C9C4B5" }} />
        ))}
        <div style={{ position: "absolute", left: 30, top: 110 + 3 * 58 - 16, width: (W - 60) * surligne, height: 50, background: "rgba(255,224,26,0.85)", borderRadius: 6 }} />
      </div>
      {c.sousTexte ? <Texte texte={c.sousTexte} x={ZONE_CENTRE_X} y={Y + 51} taille={30} couleur={BLANC} police={police} largeur={W - 120} /> : null}
      {c.texte ? <Texte texte={c.texte} x={ZONE_CENTRE_X} y={Y + 110 + 3 * 58 + 9} taille={44} couleur="#111527" police={police} largeur={W - 90} opacite={surligne} /> : null}
      {vu && c.tampon ? (
        <div style={{ position: "absolute", left: ZONE_CENTRE_X, top: Y + H - 120, width: 0, height: 0, display: "flex", justifyContent: "center", alignItems: "center" }}>
          <div style={{ transform: `rotate(-12deg) scale(${tampon})`, border: `10px solid ${ROUGE}`, borderRadius: 16, padding: "6px 26px", opacity: 0.92 }}>
            <Texte texte={c.tampon} x={0} y={0} taille={84} couleur={ROUGE} police={police} largeur={520} />
            <div style={{ width: 520, height: 90 }} />
          </div>
        </div>
      ) : null}
    </Cadre>
  );
};

export const Motion: React.FC<{ c: Calque; police: string }> = ({ c, police }) => {
  switch (c.scene) {
    case "regle":
      return <Regle c={c} police={police} />;
    case "stat":
      return <Stat c={c} police={police} />;
    case "notifs":
      return <Notifs c={c} police={police} />;
    case "liste":
      return <Liste c={c} police={police} />;
    case "document":
      return <Document c={c} police={police} />;
    default:
      return null;
  }
};

export const SCENES_MOTION = ["regle", "stat", "notifs", "liste", "document"];
