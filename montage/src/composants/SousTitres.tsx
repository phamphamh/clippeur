import React from "react";
import { AbsoluteFill, Easing, interpolate, Sequence, useCurrentFrame, useVideoConfig } from "remotion";
import { usePolice } from "../police";
import { ZONE_CENTRE_X, ZONE_LARGEUR, HAUTEUR, s2f } from "../regles";
import { styleContour, tailleQuiTient } from "../texte";
import type { GroupeST } from "../types";

// Un sous-titre : 1-2 mots en majuscules, contour noir, « pop » 0,8 → 1 en 0,1 s.
// actif : le mot en train d'être dit prend cette couleur (style « clip » : mot actif orange), les autres restent tels quels.
const Groupe: React.FC<{ g: GroupeST; police: string; taille: number; actif: string | null }> = ({ g, police, taille, actif }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const maintenant = g.debut + frame / fps;
  const iActif = actif ? g.mots.reduce((k, m, i) => (m.debut <= maintenant + 1e-3 ? i : k), 0) : -1;
  const { fontFamily, poids, pret } = usePolice(police);
  if (!pret) return null;
  const largeur = ZONE_LARGEUR - 60; // marge : contour + petit dépassement du « pop »
  const uneLigne = [g.mots.map((m) => m.texte).join(" ")];
  let lignes: typeof g.mots[] = [g.mots];
  let t = tailleQuiTient(uneLigne, fontFamily, poids, taille, largeur);
  // Trop petit sur une ligne : un mot par ligne.
  if (g.mots.length > 1 && t < taille * 0.78) {
    lignes = g.mots.map((m) => [m]);
    t = tailleQuiTient(g.mots.map((m) => m.texte), fontFamily, poids, taille, largeur);
  }
  const echelle = interpolate(frame, [0, 3], [0.8, 1], { easing: Easing.out(Easing.back(2.5)), extrapolateRight: "clamp" });
  const hauteurBloc = lignes.length * t * 1.05;
  return (
    <AbsoluteFill>
      <div
        style={{
          position: "absolute",
          left: ZONE_CENTRE_X - largeur / 2,
          width: largeur,
          top: g.y * HAUTEUR - hauteurBloc / 2,
          height: hauteurBloc,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          transform: `scale(${echelle})`,
          fontFamily,
          fontWeight: poids,
          fontSize: t,
          lineHeight: 1.05,
          textAlign: "center",
          whiteSpace: "nowrap",
        }}
      >
        {lignes.map((ligne, k) => (
          <div key={k}>
            {ligne.map((m, j) => (
              <span key={j} style={styleContour(t, actif && g.mots.indexOf(m) === iActif ? actif : m.couleur)}>
                {j > 0 ? " " : ""}
                {m.texte}
              </span>
            ))}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};

export const SousTitres: React.FC<{ groupes: GroupeST[]; police: string; taille: number; actif?: string | null }> = ({ groupes, police, taille, actif = null }) => {
  const { fps } = useVideoConfig();
  return (
    <>
      {groupes.map((g, i) => {
        const de = s2f(g.debut, fps);
        const a = Math.max(de + 1, s2f(g.fin, fps));
        return (
          <Sequence key={i} from={de} durationInFrames={a - de} layout="none">
            <Groupe g={g} police={police} taille={taille} actif={actif} />
          </Sequence>
        );
      })}
    </>
  );
};
