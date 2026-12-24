import React from "react";
import { Composition } from "remotion";
import { Montage } from "./Montage";
import { HAUTEUR, LARGEUR } from "./regles";
import type { Donnees } from "./types";

const vide: Donnees = {
  fps: 30,
  duree: 3,
  voix: null,
  plans: [],
  flashs: [],
  calques: [],
  sousTitres: { police: "Luckiest Guy", taille: 128, actif: null, groupes: [{ debut: 0.2, fin: 2.8, y: 0.33, mots: [{ texte: "PRÊT", couleur: "#FFE01A", debut: 0.2 }] }] },
  sons: [],
  zones: true,
};

// Aperçu : npm run studio -- --props=out/<nom>.props.json (fichier écrit par npm run video)
export const Racine: React.FC = () => (
  <Composition
    id="Montage"
    component={Montage}
    width={LARGEUR}
    height={HAUTEUR}
    fps={30}
    durationInFrames={90}
    defaultProps={vide}
    calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, Math.round(props.duree * props.fps)) })}
  />
);
