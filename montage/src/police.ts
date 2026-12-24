import { useEffect, useState } from "react";
import { continueRender, delayRender } from "remotion";
import { loadFont as luckiest } from "@remotion/google-fonts/LuckiestGuy";
import { loadFont as montserrat } from "@remotion/google-fonts/Montserrat";
import { loadFont as lilita } from "@remotion/google-fonts/LilitaOne";
import { loadFont as titan } from "@remotion/google-fonts/TitanOne";

// Polices proposées pour les sous-titres et les calques (Google Fonts, téléchargées au rendu).
const POLICES: Record<string, () => { fontFamily: string; waitUntilDone: () => Promise<void>; poids: number }> = {
  "Luckiest Guy": () => ({ ...luckiest("normal", { weights: ["400"], subsets: ["latin", "latin-ext"] }), poids: 400 }),
  Montserrat: () => ({ ...montserrat("normal", { weights: ["900"], subsets: ["latin", "latin-ext"] }), poids: 900 }),
  "Lilita One": () => ({ ...lilita("normal", { weights: ["400"], subsets: ["latin", "latin-ext"] }), poids: 400 }),
  "Titan One": () => ({ ...titan("normal", { weights: ["400"], subsets: ["latin", "latin-ext"] }), poids: 400 }),
  // la légende de contexte (texte posé, façon légende TikTok, pas la police des sous-titres)
  "Montserrat Bold": () => ({ ...montserrat("normal", { weights: ["700"], subsets: ["latin", "latin-ext"] }), poids: 700 }),
};
export const NOMS_POLICES = Object.keys(POLICES);

type Entree = { fontFamily: string; poids: number; pret: boolean; attente: Promise<void> };
const cache: Record<string, Entree> = {};

const police = (nom: string): Entree => {
  const cle = POLICES[nom] ? nom : "Luckiest Guy";
  if (!cache[cle]) {
    const r = POLICES[cle]();
    const e: Entree = { fontFamily: r.fontFamily, poids: r.poids, pret: false, attente: Promise.resolve() };
    e.attente = r.waitUntilDone().then(() => {
      e.pret = true;
    });
    cache[cle] = e;
  }
  return cache[cle];
};

// Renvoie la police et « pret » : on ne mesure le texte qu'une fois la police chargée
// (sinon la mesure est faite avec une police de secours et le texte déborde).
export const usePolice = (nom: string) => {
  const p = police(nom);
  const [pret, setPret] = useState(p.pret);
  const [attente] = useState(() => (p.pret ? null : delayRender(`police ${nom}`)));
  useEffect(() => {
    if (attente === null) return;
    p.attente.then(() => {
      setPret(true);
      continueRender(attente);
    });
  }, [attente, p]);
  return { fontFamily: p.fontFamily, poids: p.poids, pret };
};
