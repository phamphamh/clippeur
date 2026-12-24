// Données prêtes à rendre, produites par src/preparer.mjs (temps en secondes, couleurs en hexa).
export type Plan = {
  src: string;
  image: boolean;
  debut: number;
  fin: number;
  depuis: number;
  vitesse: number;
  dureeClip: number | null;
  zoom: number; // en %, négatif = zoom arrière
  pile?: { cx: number; cy: number; image?: string; hf?: number; libre?: boolean }[] | null; // écran coupé en deux : visage du haut, visage du bas (fractions de la source)
  pileHauteur?: number; // hauteur de la zone gardée autour de chaque visage (fraction de la source)
  pileRatio?: number; // largeur/hauteur de la source
  grille?: boolean; // source = grille de webcams 2×2 : chaque moitié reste dans la case de son visage
  echelle: number; // agrandissement fixe (1.12 = +12 %), pour sortir un cadre du champ
  glisse: "gauche" | "droite" | "haut" | "bas" | null;
  punchs: number[]; // relatifs au début du plan
  punchForce: number; // 0.15 = +15 %
  secousses: number[];
  entree: "aucune" | "zoomFlou";
  cadrage: "centre" | "gauche" | "droite" | "haut" | "bas" | number;
  ajustement: "remplir" | "flou";
  volume: number;
};

export type Flash = {
  t: number;
  duree: number;
  couleur: string;
  // fondu façon Chrollo : entrée, tenue, sortie (s) et opacité maxi ; absent = flash classique
  fondu?: { entree: number; tenue: number; sortie: number; opacite: number } | null;
};

export type MotST = { texte: string; couleur: string; debut: number };
export type GroupeST = { debut: number; fin: number; y: number; mots: MotST[] };

export type Calque = {
  type: "texte" | "compteur" | "image" | "barre" | "fleche" | "commentaire" | "badge" | "abonne" | "reve" | "jeter" | "etiquette" | "hud" | "envol" | "accroche" | "motion" | "legende";
  // motion (scènes plein écran, composants/Motion.tsx)
  scene?: "regle" | "stat" | "notifs" | "liste" | "document";
  titre?: string;
  etiquette?: string;
  etiquetteA?: number;
  zone?: [number, number];
  zoneA?: number;
  curseur?: [number, number][];
  graduations?: number;
  items?: string[];
  cadence?: number;
  barre?: number;
  pourcent?: number;
  tampon?: string;
  tamponA?: number;
  suit?: boolean;
  assombrir?: boolean;
  vers?: [number, number]; // etiquette : le point visé (fraction de l'image)
  versFin?: [number, number]; // etiquette : le point visé à la fin du calque (il glisse, pour suivre un objet)
  valeurs?: [number, number][]; // hud : [t depuis le début du calque, valeur] ; la valeur défile entre deux clés
  fissure?: number; // hud : instant (s depuis le début) où l'afficheur se fissure
  explose?: number; // hud : instant où il vole en éclats (il disparaît)
  monte?: number; // envol : de combien de px le texte monte
  chute?: boolean; // image : tombe du haut et rebondit au lieu de « pop »
  sansFond?: boolean; // etiquette : l'écriture seule avec un contour, sans boîte (règle n° 1 du studio)
  debut: number;
  fin: number;
  couleur: string | null;
  x?: number; // centre, en fraction de la largeur
  y?: number; // centre, en fraction de la hauteur
  taille?: number;
  texte?: string;
  sousTexte?: string;
  de?: number;
  a?: number;
  defilement?: number;
  prefixe?: string;
  suffixe?: string;
  src?: string;
  estImage?: boolean;
  largeur?: number;
  rotation?: number;
  angle?: number;
  barreA?: number;
  forme?: "croix" | "barre";
  pseudo?: string;
  depuis?: number; // reve : point d'entrée de la vidéo (s)
  dureeClip?: number | null;
  cote?: "gauche" | "droite";
  nuage?: { W: number; H: number; cx: number; cy: number; bx: number; by: number; bulles: { x: number; y: number; r: number }[]; haut: number; bas: number; bord: number }; // reve : côté du nuage par rapport à la tête
};

export type Son = { t: number; son: string; src: string; volume: number };

export type Donnees = {
  fps: number;
  duree: number;
  voix: { src: string; volume: number } | null;
  plans: Plan[];
  flashs: Flash[];
  calques: Calque[];
  sousTitres: { police: string; taille: number; actif: string | null; groupes: GroupeST[] }; // actif : couleur du mot en train d'être dit
  sons: Son[];
  zones: boolean;
};
