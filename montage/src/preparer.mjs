// Transforme une timeline écrite à la main (contenu/videos/<n>/timeline.json) en données prêtes à rendre :
// temps en secondes résolus (un temps peut être un mot de la voix), fins de plans, flashs et bruitages
// automatiques, sous-titres regroupés par 1-2 mots. Utilisé par scripts/fabriquer.mjs (Node).
// Aucune dépendance : fonctions pures, testables à part.

export const FPS = 30;

export const PALETTE = {
  blanc: "#FFFFFF",
  rouge: "#FF2B2B",
  vert: "#36F25A",
  jaune: "#FFE01A",
  cyan: "#1FE6FF",
  violet: "#B44DFF",
  bleu: "#2F7BFF",
  orange: "#FF8A1F",
  rose: "#FF4FC8",
  noir: "#000000",
  "vert-valide": "#038612", // le vert de la coche de validation (banque/clips/coche-verte.png) pour le fondu « bonne nouvelle »
};

// Bruitages fabriqués par scripts/sons.mjs.
// Les sons téléchargés de banque/banque.json s'ajoutent à cette liste par leur nom (options.banque).
export const SONS_FABRIQUES = ["woosh", "woosh-grave", "sourd", "nope"];
// Gain propre à chaque bruitage (multiplié par volumeBruitages).
// Réglés pour tomber au même niveau perçu que la banque normalisée (scripts/normaliser-banque.mjs, cible -25 LUFS).
export const GAIN_SON = { woosh: 1.0, "woosh-grave": 1.0, sourd: 0.69, nope: 0.54 };
// Avance sur la coupe (s) quand le son est posé sur un flash : son moment fort tombe sur la coupe.
export const AVANCE_SON = { woosh: 0.12, "woosh-grave": 0.2, sourd: 0, nope: 0 };
// « transition » = la règle automatique : woosh-grave si le flash dure au moins SEUIL_GRAVE (grosse transition),
// sinon une transition douce, qui tourne dans TRANSITIONS_DOUCES sans jamais répéter la même deux fois de suite.
export const SEUIL_GRAVE = 0.3;
export const TRANSITIONS_DOUCES = ["transition-1", "transition-3", "transition-7", "transition-9", "woosh"];
// Sons tendance (mèmes) : jamais automatiques, 2-3 par vidéo au plus .
export const SONS_TENDANCE = ["fa", "wallahi", "get-out", "godzilla", "minecraft-cave", "annihilation", "taco-bell", "vine-boom", "bua-wa-wa", "rude", "credit-score", "undertaker-bell", "cinematic-boom", "hells-kitchen", "awkward-moment", "awkward-pause-1", "awkward-pause-2", "tiktok-core", "bone-crack", "blinking", "build-up", "anime-punch", "tik-tik"];
export const TENDANCE_MAX = 3;
// Petit son doux par défaut sur chaque punch (zoom brusque) ; "sonPunch": false pour l'enlever.
export const SON_PUNCH = "camera-shutter";
// Sons retirés le 17/10 : une timeline qui les cite reste rendable, ils sont ignorés.
export const SONS_RETIRES = ["woosh-aigu", "swipe", "glitch", "riser", "pop", "pop-aigu", "pop-clic", "boom", "boom-sec", "boom-grave", "ding", "caisse", "disque", "montee"];

// Ambiance « sobre » (« trop répétitif », des dings, des cloches, pas de mèmes) :
// "ambiance": "sobre" dans la timeline → les sons sont tirés dans des FAMILLES de la banque (champ "famille" de
// banque.json) au lieu d'une rotation fixe. "@famille" (ex. "@ding") = un son de cette famille, jamais un des
// 2 derniers de la même famille ; tirage stable pour une même timeline (graine = nom).
export const AMBIANCES = {
  sobre: { transition: "@trans", punch: "@ding", texte: "@clic", image: "@notif", fleche: "@clic", abonne: "@notif", badge: "@ding", commentaire: "@notif", compteur: "@ding", etiquette: "@clic", popTous: 4 },
  // « studio » (« les petits cling, j'aime pas », « les clochettes de merde ») : la banque
  // d'origine. Transitions douces à chaque coupe (transition-1/3/7/9, woosh), pas de notification, et le
  // « doum » (cinematic-boom) seulement sur les moments choc.
  studio: { punch: "cinematic-boom", popTous: 0 },
};

export const TYPES_CALQUES = ["texte", "compteur", "image", "barre", "fleche", "commentaire", "badge", "abonne", "reve", "jeter", "etiquette", "hud", "envol", "accroche", "motion", "legende"];
export const SCENES_MOTION = ["regle", "stat", "notifs", "liste", "document"];
// Petit son doux posé à l'apparition de chaque calque (« faut les spammer »).
// Le compteur sonne à l'arrivée du chiffre, la carte barrée quand la croix se trace.
const SON_CALQUE = {
  texte: "camera-click",
  image: "camera-click",
  fleche: "camera-click",
  abonne: "camera-click",
  reve: "camera-click", // au moment où le nuage gonfle
  badge: "ding",
  commentaire: "discord-notif",
  compteur: "cash-register",
  barre: "nope",
  etiquette: "camera-click", // quand la boîte arrive (0,2 s après l'entrée)
};

// Calque « reve » : place du nuage et des 3 petites bulles (px), gardés dans la zone sûre TikTok
// (x 96 → 880, y 240 → 1380). La pointe (x, y) est la tête de l'avatar ; le nuage part du côté « cote ».
export const geometrieReve = (c) => {
  const Z = { gauche: 96, droite: 880, haut: 240, bas: 1380 };
  const bord = 12;
  const W = Math.min(c.largeur ?? 620, Z.droite - Z.gauche - 2 * bord - 8);
  const H = Math.round(W * 0.74);
  const hx = (c.x ?? 0.5) * 1080;
  const hy = (c.y ?? 0.55) * 1920;
  const sens = c.cote === "gauche" ? -1 : 1;
  const borne = (v, min, max) => Math.min(max, Math.max(min, v));
  const cx = borne(hx + sens * W * 0.28, Z.gauche + W / 2 + bord + 4, Z.droite - W / 2 - bord - 4);
  const cy = borne(hy - H / 2 - 210 * (W / 620), Z.haut + H / 2 + bord + 4, Z.bas - H / 2 - bord - 4);
  const bx = cx - sens * W * 0.16;
  const by = cy + H * 0.4;
  const e = W / 620;
  const bulles = [
    { f: 0.12, r: 13 },
    { f: 0.4, r: 21 },
    { f: 0.7, r: 31 },
  ].map((b) => ({ x: hx + (bx - hx) * b.f, y: hy - 30 + (by - hy + 30) * b.f, r: b.r * e }));
  // boîte qui englobe nuage + bulles (pour écarter les sous-titres)
  const haut = cy - H / 2 - bord - 8;
  const bas = Math.max(cy + H / 2 + bord + 8, ...bulles.map((b) => b.y + b.r + 8));
  return { W, H, cx, cy, bx, by, bulles, haut, bas, bord };
};

export const couleur = (c, defaut = PALETTE.blanc) => {
  if (c == null) return defaut;
  const nom = String(c).toLowerCase();
  if (PALETTE[nom]) return PALETTE[nom];
  if (/^#[0-9a-f]{3,8}$/i.test(c)) return c;
  return null;
};

// ---------- Mots ----------

const sansAccents = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "");
// Ce qu'on affiche : majuscules, ponctuation de fin retirée sauf ! et ?
export const affichage = (s) =>
  s
    .replace(/[’`]/g, "'")
    .replace(/[«»"“”]/g, "")
    .replace(/^[\s.,;:…]+/, "")
    .replace(/[\s.,;:…]+$/, "")
    .toLocaleUpperCase("fr-FR");
// La clé de comparaison : sans accents ni ponctuation (sauf - ' et espace).
export const cle = (s) =>
  sansAccents(affichage(s))
    .replace(/[!?]/g, "")
    .replace(/\s+/g, " ")
    .trim();

const finitPhrase = (s) => /[.,;:!?…]["»”]?$/.test(s.trim());

// Les mots courts « s'accrochent » au mot suivant dans un sous-titre (« LE JEU », « DANS ROBUX »).
const PETITS = new Set(
  "LE LA LES L' DE DU DES D' UN UNE A AU AUX ET OU EN JE J'AI J' TU IL ELLE ON NE N' SI QUE QU' SE S' SA SON SES MA MON MES TA TON TES CE CET CETTE CES Y OU DANS POUR SUR AVEC SANS PAR C'EST CEST TRES PLUS LUI VOUS NOUS LEUR"
    .split(" "),
);
const estPetit = (u) => u.mots === 1 && (u.cle.length <= 2 || PETITS.has(u.cle) || /^\d{1,3}$/.test(u.cle));

// Recolle les morceaux de Whisper et forme des « unités » d'affichage.
// - « Counter » + « -Strike » → « COUNTER-STRIKE » ; « aujourd' » + « hui » → « AUJOURD'HUI »
// - « 10 » + « 000 » → « 10 000 » (jamais coupé)
// - expressions (clés à plusieurs mots de la table couleurs, ou liste expressions) → une seule unité
export const unites = (motsBruts, couleurs = {}, expressions = []) => {
  const mots = motsBruts
    .filter((m) => m && typeof m.mot === "string" && m.mot.trim() !== "")
    .map((m) => ({ brut: m.mot.trim(), debut: m.debut, fin: m.fin }));
  // 1. Morceaux collés (sans espace)
  const colles = [];
  for (const m of mots) {
    const prec = colles.at(-1);
    const morceau =
      prec &&
      (/^[-'’]/.test(m.brut) ||
        /^[.,;:!?…%]+$/.test(m.brut) ||
        (/[-'’]$/.test(prec.brut) && !/\s-$/.test(prec.brut)));
    if (morceau) {
      prec.brut += m.brut;
      prec.fin = m.fin;
    } else colles.push({ ...m });
  }
  // 2. Nombres « 10 000 »
  const nombres = [];
  for (const m of colles) {
    const prec = nombres.at(-1);
    if (prec && /^\d{1,3}( \d{3})*$/.test(prec.brut) && /^\d{3}\b/.test(m.brut) && m.debut - prec.fin < 0.3) {
      prec.brut += " " + m.brut;
      prec.fin = m.fin;
    } else nombres.push({ ...m });
  }
  let liste = nombres.map((m) => ({
    texte: affichage(m.brut),
    // it01 (In This Town, anglais) : la même chose sans passer en majuscules (sousTitres.casse = "telle")
    texteCasse: affichage(m.brut).length ? m.brut.replace(/[’`]/g, "'").replace(/[«»"“”]/g, "").replace(/^[\s.,;:…]+/, "").replace(/[\s.,;:…]+$/, "") : "",
    cle: cle(m.brut),
    debut: m.debut,
    fin: m.fin,
    ponctuation: finitPhrase(m.brut),
    mots: 1,
  }));
  // 3. Expressions à plusieurs mots
  const multi = [...Object.keys(couleurs), ...expressions]
    .map((e) => cle(e).split(" "))
    .filter((e) => e.length > 1)
    .sort((a, b) => b.length - a.length);
  const fusion = [];
  for (let i = 0; i < liste.length; ) {
    const trouve = multi.find((e) => e.every((p, k) => liste[i + k] && liste[i + k].cle === p));
    if (trouve) {
      const bloc = liste.slice(i, i + trouve.length);
      fusion.push({
        texte: bloc.map((u) => u.texte).join(" "),
        cle: bloc.map((u) => u.cle).join(" "),
        debut: bloc[0].debut,
        fin: bloc.at(-1).fin,
        ponctuation: bloc.at(-1).ponctuation,
        mots: bloc.length,
      });
      i += trouve.length;
    } else fusion.push(liste[i++]);
  }
  // 4. Couleurs
  const table = Object.fromEntries(Object.entries(couleurs).map(([k, v]) => [cle(k), v]));
  return fusion.map((u) => ({ ...u, couleur: table[u.cle] ? couleur(table[u.cle]) : null }));
};

// Regroupe les unités en sous-titres de 1 à motsMax unités.
export const groupes = (liste, { motsMax = 2, caracteresMax = 13, pauseMax = 0.3, tenue = 0.35 } = {}) => {
  const res = [];
  let i = 0;
  while (i < liste.length) {
    const g = [liste[i]];
    while (g.length < motsMax && i + 1 < liste.length) {
      const cur = g.at(-1);
      const nxt = liste[i + 1];
      if (cur.ponctuation) break;
      if (nxt.debut - cur.fin > pauseMax) break;
      if (cur.couleur && !estPetit(cur)) break; // le mot fort finit son sous-titre
      const longueur = g.reduce((n, u) => n + u.texte.length + 1, 0) + nxt.texte.length;
      if (!estPetit(cur)) {
        if (longueur > caracteresMax) break;
        const apres = liste[i + 2];
        // un petit mot va plutôt avec le mot qui le suit
        if (estPetit(nxt) && !nxt.ponctuation && apres && apres.debut - nxt.fin <= pauseMax) break;
      }
      g.push(nxt);
      i++;
    }
    res.push(g);
    i++;
  }
  return res.map((g, k) => {
    const suivant = res[k + 1];
    const debut = g[0].debut;
    let fin = g.at(-1).fin + tenue;
    if (suivant) fin = Math.min(fin, suivant[0].debut);
    fin = Math.max(fin, debut + 2 / FPS);
    if (suivant && suivant[0].debut > debut) fin = Math.min(fin, suivant[0].debut);
    return {
      debut,
      fin,
      mots: g.map((u) => ({ texte: u.texte, couleur: u.couleur ?? PALETTE.blanc, debut: u.debut })),
    };
  });
};

// ---------- Temps ----------

// Un temps s'écrit en secondes (4.5) ou par un mot de la voix :
//   "Robux"      → début de la 1re occurrence (dans la fenêtre du plan si on est dans un plan)
//   "Robux#2"    → 2e occurrence
//   "Robux@fin"  → fin du mot
//   "Robux+0.2"  → décalé de 0,2 s (aussi "-0.1")
export const resoudreTemps = (valeur, liste, { fenetre = null, contexte = "" } = {}) => {
  if (typeof valeur === "number") return valeur;
  if (typeof valeur !== "string") throw new Error(`${contexte} : temps invalide (${JSON.stringify(valeur)})`);
  const m = valeur.match(/^(.+?)(?:#(\d+))?(@fin)?([+-]\d+(?:\.\d+)?)?$/);
  if (!m) throw new Error(`${contexte} : temps illisible « ${valeur} »`);
  const [, motTexte, rang, aLaFin, decalage] = m;
  const recherche = cle(motTexte);
  const n = rang ? Number(rang) : 1;
  const correspond = (u) => u.cle === recherche || u.cle.split(" ").includes(recherche) || u.cle.replace(/ /g, "") === recherche.replace(/ /g, "");
  let candidats = liste.filter(correspond);
  if (fenetre && !rang) {
    const dedans = candidats.filter((u) => u.debut >= fenetre[0] - 0.05 && u.debut < fenetre[1]);
    if (dedans.length) candidats = dedans;
  }
  const u = candidats[n - 1];
  if (!u) throw new Error(`${contexte} : le mot « ${motTexte} »${rang ? ` n°${n}` : ""} n'est pas dans le minutage`);
  return (aLaFin ? u.fin : u.debut) + (decalage ? Number(decalage) : 0);
};

// ---------- Timeline complète ----------

const IMAGES = /\.(png|jpe?g|webp|gif|svg)$/i;
const enListe = (v) => (v == null ? [] : Array.isArray(v) ? v : [v]);

// t = timeline brute ; minutage = { mots } ; options.media(chemin) → chemin publié (staticFile) ;
// options.dureeMedia(chemin) → durée en s ou null
export const preparer = (t, minutage, options = {}) => {
  const erreurs = [];
  const alertes = [];
  // Sons disponibles : fabriqués + banque téléchargée ({ nom, src, volume, avance }).
  const banque = Object.fromEntries((options.banque ?? []).map((b) => [b.nom, b]));
  const sonsDispo = [...SONS_FABRIQUES, ...Object.keys(banque)];
  const retire = (n) => !banque[n] && SONS_RETIRES.includes(n);
  const familles = {};
  Object.values(banque).forEach((b) => b.famille && (familles[b.famille] ??= []).push(b.nom));
  const ambiance = t.ambiance ? AMBIANCES[t.ambiance] : null;
  if (t.ambiance && !ambiance) erreurs.push(`ambiance « ${t.ambiance} » inconnue (${Object.keys(AMBIANCES).join(", ")})`);
  const sonConnu = (n) => n === "transition" || sonsDispo.includes(n) || retire(n) || (typeof n === "string" && n.startsWith("@") && !!familles[n.slice(1)]);
  // tirage pseudo-aléatoire stable (même timeline = mêmes sons)
  let graine = [...String(t.nom ?? "x")].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7);
  const hasard = () => ((graine = (graine * 1664525 + 1013904223) >>> 0) / 2 ** 32);
  // "accent" (ou rien, en ambiance) = le son de punch de l'ambiance ; false = aucun
  const sonDuPunch = (v) => (v === "accent" || v == null ? (ambiance ? ambiance.punch : v == null ? SON_PUNCH : SON_PUNCH) : v);
  const derniers = {};
  const tirer = (fam) => {
    const liste = familles[fam] ?? [];
    if (!liste.length) return null;
    const recents = derniers[fam] ?? [];
    const choix = liste.filter((n) => !recents.includes(n));
    const nom = (choix.length ? choix : liste)[Math.floor(hasard() * (choix.length || liste.length))];
    derniers[fam] = [...recents, nom].slice(-Math.min(2, liste.length - 1));
    return nom;
  };
  const listeSons = () => `disponibles : ${sonsDispo.join(", ")}, ou « transition »`;
  const media = options.media ?? ((c) => c);
  const dureeMedia = options.dureeMedia ?? (() => null);
  const essai = (fn, defaut = null) => {
    try {
      return fn();
    } catch (e) {
      erreurs.push(e.message);
      return defaut;
    }
  };

  // Couleurs
  const couleurs = t.couleurs ?? {};
  for (const [mot, c] of Object.entries(couleurs)) if (!couleur(c)) erreurs.push(`couleurs : « ${c} » inconnue pour ${mot}`);

  const liste = unites(minutage?.mots ?? [], couleurs, t.expressions ?? []);
  // sousTitres.casse = "telle" : les mots tels qu'écrits (minuscules gardées), comme les « In This Town » anglais
  if (t.sousTitres?.casse === "telle") for (const u of liste) if (u.texteCasse) u.texte = u.texteCasse;
  const dernierMot = liste.at(-1)?.fin ?? 0;

  // Durée
  const plansBruts = t.plans ?? [];
  if (!plansBruts.length) erreurs.push("aucun plan");
  const finsDonnees = plansBruts.map((p) => p.fin).filter((f) => f != null);
  let duree = t.duree ?? Math.max(dernierMot + 0.5, ...finsDonnees.map((f) => (typeof f === "number" ? f : 0)));
  const jusqua = options.jusqua ?? null;

  // Plans
  const plans = [];
  plansBruts.forEach((p, k) => {
    const ctx = `plan ${k + 1}${p.fichier ? ` (${p.fichier})` : ""}`;
    const debut = essai(() => resoudreTemps(p.debut ?? (k === 0 ? 0 : null), liste, { contexte: ctx }), 0);
    const suivant = plansBruts[k + 1];
    const finBrute =
      p.fin ?? (suivant ? suivant.debut : null) ?? duree;
    const fin = essai(() => resoudreTemps(finBrute, liste, { contexte: ctx }), debut + 1);
    if (!p.fichier) erreurs.push(`${ctx} : fichier manquant`);
    if (fin <= debut) erreurs.push(`${ctx} : fin (${fin}) avant le début (${debut})`);
    const image = IMAGES.test(p.fichier ?? "");
    const fenetre = [debut, fin];
    const temps = (v, nom) => enListe(v).map((x) => essai(() => resoudreTemps(x, liste, { fenetre, contexte: `${ctx} ${nom}` }), debut) - debut);
    const depuis = p.depuis ?? 0;
    const vitesse = p.vitesse ?? 1;
    const dureeClip = image ? null : dureeMedia(p.fichier);
    if (dureeClip != null && depuis + (fin - debut) * vitesse > dureeClip + 0.05)
      alertes.push(`${ctx} : le clip dure ${dureeClip.toFixed(2)} s, il manque ${(depuis + (fin - debut) * vitesse - dureeClip).toFixed(2)} s → dernière image figée`);
    if (p.entree && !["zoomFlou", "aucune"].includes(p.entree)) erreurs.push(`${ctx} : entree « ${p.entree} » inconnue (zoomFlou)`);
    plans.push({
      k,
      src: p.fichier ? media(p.fichier) : "",
      image,
      debut,
      fin,
      depuis,
      vitesse,
      dureeClip,
      zoom: p.zoom ?? (image ? 8 : 0),
      glisse: p.glisse ?? null,
      punchs: temps(p.punch, "punch"),
      punchForce: (p.punchForce ?? 15) / 100,
      secousses: temps(p.secousse, "secousse"),
      entree: p.entree ?? "aucune",
      cadrage: p.cadrage ?? "centre",
      echelle: p.echelle ?? 1,
      pile: p.pile ? p.pile.map((v) => (v.image ? { ...v, image: media(v.image) } : v)) : null,
      pileHauteur: p.pileHauteur ?? 0.62,
      grille: p.grille ?? false,
      pileRatio: p.pileRatio ?? 16 / 9,
      ajustement: p.ajustement ?? "remplir",
      volume: p.volume ?? 0,
      sousTitres: p.sousTitres ?? null,
      sonPunch: sonDuPunch(p.sonPunch ?? t.sonPunch),
    });
    if (p.son != null && p.son !== false && !sonConnu(p.son)) erreurs.push(`${ctx} : son « ${p.son} » inconnu (${listeSons()})`);
    if (p.sonPunch != null && p.sonPunch !== false && p.sonPunch !== "accent" && !sonConnu(p.sonPunch)) erreurs.push(`${ctx} : sonPunch « ${p.sonPunch} » inconnu (${listeSons()})`);
  });
  plans.sort((a, b) => a.debut - b.debut);
  for (let k = 1; k < plans.length; k++) {
    const trou = plans[k].debut - plans[k - 1].fin;
    if (trou > 0.04) alertes.push(`trou noir de ${trou.toFixed(2)} s entre ${plans[k - 1].fin.toFixed(2)} et ${plans[k].debut.toFixed(2)} s`);
    if (trou < -0.04) alertes.push(`plans ${k} et ${k + 1} se chevauchent de ${(-trou).toFixed(2)} s (le second passe devant)`);
  }
  if (plans.length && plans[0].debut > 0.04) alertes.push(`rien à l'image avant ${plans[0].debut} s`);
  if (plans.length) duree = Math.max(duree, ...plans.map((p) => p.fin).filter((f) => f <= (t.duree ?? Infinity)));
  if (t.duree) duree = t.duree;

  // Flashs
  const reglageAuto = t.flashAuto === false ? null : { duree: 0.15, couleur: "blanc", ...(typeof t.flashAuto === "object" ? t.flashAuto : {}) };
  const flashs = [];
  plans.forEach((plan) => {
    const p = plansBruts[plan.k];
    if (p.flash === false) return;
    const premier = plan.debut < 0.04;
    if (premier && !p.flash && !t.flashOuverture) return;
    if (!reglageAuto && !p.flash) return;
    const r = { ...(reglageAuto ?? { duree: 0.15, couleur: "blanc" }), ...(typeof p.flash === "object" ? p.flash : {}) };
    flashs.push({ t: plan.debut, duree: r.duree, couleur: couleur(r.couleur) ?? PALETTE.blanc, auto: true, son: p.son ?? r.son ?? "transition" });
    if (r.son != null && r.son !== false && !sonConnu(r.son)) erreurs.push(`flashAuto : son « ${r.son} » inconnu (${listeSons()})`);
  });
  enListe(t.flashs).forEach((f, k) => {
    const ctx = `flash ${k + 1}`;
    const c = couleur(f.couleur ?? "blanc");
    if (!c) erreurs.push(`${ctx} : couleur inconnue`);
    if (f.son != null && f.son !== false && !sonConnu(f.son)) erreurs.push(`${ctx} : son « ${f.son} » inconnu (${listeSons()})`);
    // forme « fondu » (façon Chrollo) : l'image tire vers la couleur (entree), y reste un instant (tenue), puis revient
    // à la normale (sortie). Jamais pleine couleur : une teinte posée sur l'image (opacite 0,6). Sinon : flash classique qui claque puis se dissipe sur « duree ».
    const fondu = f.forme === "fondu"
      ? { entree: f.entree ?? 0.12, tenue: f.tenue ?? 0.1, sortie: f.sortie ?? 0.4, opacite: f.opacite ?? 0.6 }
      : null;
    flashs.push({ t: essai(() => resoudreTemps(f.t, liste, { contexte: ctx }), 0), duree: fondu ? fondu.entree + fondu.tenue + fondu.sortie : f.duree ?? 0.15,
      couleur: c ?? PALETTE.blanc, auto: false, son: f.son ?? "transition", fondu });
  });
  flashs.sort((a, b) => a.t - b.t);
  flashs.forEach((f) => {
    if (!f.fondu && (f.duree < 0.05 || f.duree > 1)) alertes.push(`flash à ${f.t.toFixed(2)} s : durée ${f.duree} s (viser 0,1-0,4)`);
  });

  // Calques
  const calques = [];
  enListe(t.calques).forEach((c, k) => {
    const ctx = `calque ${k + 1} (${c.type})`;
    if (!TYPES_CALQUES.includes(c.type)) {
      erreurs.push(`${ctx} : type inconnu (${TYPES_CALQUES.join(", ")})`);
      return;
    }
    const debut = essai(() => resoudreTemps(c.debut, liste, { contexte: ctx }), 0);
    const fin = c.fin != null ? essai(() => resoudreTemps(c.fin, liste, { contexte: ctx }), debut + 1) : debut + (c.duree ?? 1.2);
    if (fin <= debut) erreurs.push(`${ctx} : fin avant début`);
    const coul = c.couleur != null ? couleur(c.couleur) : null;
    if (c.couleur != null && !coul) erreurs.push(`${ctx} : couleur « ${c.couleur} » inconnue`);
    const sortie = { ...c, debut, fin, couleur: coul };
    if (c.fichier) sortie.src = media(c.fichier);
    if (c.fichier) sortie.estImage = IMAGES.test(c.fichier);
    if (c.type === "barre" && c.barreA != null) sortie.barreA = essai(() => resoudreTemps(c.barreA, liste, { contexte: ctx }), debut) - debut;
    if (c.type === "texte" && !c.texte) erreurs.push(`${ctx} : texte manquant`);
    if (c.type === "compteur" && (c.de == null || c.a == null)) erreurs.push(`${ctx} : il faut "de" et "a"`);
    if ((c.type === "image" || c.type === "jeter") && !c.fichier) erreurs.push(`${ctx} : fichier manquant`);
    const estPoint = (p) => Array.isArray(p) && p.length === 2 && p.every((v) => typeof v === "number");
    if (c.type === "etiquette") {
      if (!c.texte) erreurs.push(`${ctx} : texte manquant`);
      if (!estPoint(c.vers)) erreurs.push(`${ctx} : "vers" = [x, y] (le point visé, en fraction de l'image)`);
      if (c.versFin != null && !estPoint(c.versFin)) erreurs.push(`${ctx} : "versFin" = [x, y]`);
    }
    if (c.type === "hud") {
      if (!Array.isArray(c.valeurs) || !c.valeurs.length || !c.valeurs.every(estPoint)) erreurs.push(`${ctx} : "valeurs" = [[t, valeur], …] (t en secondes depuis le début du calque)`);
    }
    if (c.type === "envol" && !c.texte) erreurs.push(`${ctx} : texte manquant`);
    if (c.type === "motion" && !SCENES_MOTION.includes(c.scene)) erreurs.push(`${ctx} : scene « ${c.scene} » inconnue (${SCENES_MOTION.join(", ")})`);
    if (c.type === "reve") {
      if (!c.fichier && !c.texte) erreurs.push(`${ctx} : il faut "fichier" ou "texte"`);
      if (c.cote && !["gauche", "droite"].includes(c.cote)) erreurs.push(`${ctx} : cote « ${c.cote} » inconnu (gauche, droite)`);
      sortie.nuage = geometrieReve(c);
      if (c.x == null || c.y == null) alertes.push(`${ctx} : "x" et "y" (la tête de l'avatar) non donnés, pointe au centre de l'image`);
      if (c.fichier && !IMAGES.test(c.fichier)) {
        const d = dureeMedia(c.fichier);
        sortie.dureeClip = d;
        const besoin = (c.depuis ?? 0) + (fin - debut);
        if (d != null && besoin > d + 0.05) alertes.push(`${ctx} : la vidéo dure ${d.toFixed(2)} s, il en faut ${besoin.toFixed(2)} → elle repart du début`);
      }
    }
    calques.push(sortie);
  });

  // Sous-titres
  const reglST = { motsMax: 2, caracteresMax: 13, position: "haut", taille: 165, police: "Luckiest Guy", ...(t.sousTitres ?? {}) };
  const groupesST = t.sousTitres === false ? [] : groupes(liste, reglST);
  const positionY = (pos) => (pos === "bas" ? 0.64 : pos === "milieu" ? 0.5 : pos === "haut" ? 0.33 : typeof pos === "number" ? pos : 0.33);
  const alerteReve = new Set();
  groupesST.forEach((g) => {
    const plan = [...plans].reverse().find((p) => g.debut >= p.debut - 0.01 && g.debut < p.fin);
    const zone = enListe(t.sousTitresBas).find((z) => g.debut >= z[0] && g.debut < z[1]);
    g.y = positionY(zone ? "bas" : plan?.sousTitres ?? reglST.position);
    // Pendant une bulle de pensée, le sous-titre se pousse là où il ne la touche pas (haut, sinon bas, sinon milieu).
    const reve = calques.find((c) => c.type === "reve" && c.nuage && g.debut < c.fin && g.fin > c.debut);
    if (reve && !zone) {
      const demi = (reglST.taille * 2.2) / 2; // jusqu'à 2 lignes
      const touche = (y) => y * 1920 + demi > reve.nuage.haut && y * 1920 - demi < reve.nuage.bas;
      if (touche(g.y)) {
        const libre = [0.33, 0.64, 0.5, 0.25].find((y) => !touche(y));
        if (libre != null) g.y = libre;
        else if (!alerteReve.has(reve)) {
          alerteReve.add(reve);
          alertes.push(`bulle de pensée à ${reve.debut.toFixed(2)} s : les sous-titres la chevauchent (nuage trop grand ou trop au milieu)`);
        }
      }
    }
  });

  // Un sous-titre à cheval sur un changement de plan prend, à la coupe, la hauteur du plan affiché (contrôleur,
  // 27/11 : « A TOUJOURS » restait 0,4 s sur la bouche après le passage en plein écran, il gardait la hauteur
  // de l'écran coupé). On le coupe en deux à la coupe ; s'il commence juste avant, il prend la nouvelle hauteur.
  if (!enListe(t.sousTitresBas).length) {
    for (let i = groupesST.length - 1; i >= 0; i--) {
      const g = groupesST[i];
      const suivant = plans.find((p) => p.debut > g.debut && p.debut < g.fin - 0.03 && p.sousTitres != null && Math.abs(positionY(p.sousTitres) - g.y) > 0.005);
      if (!suivant) continue;
      if (suivant.debut - g.debut < 0.07) g.y = positionY(suivant.sousTitres);
      else if (g.fin - suivant.debut < 0.1) continue; // morceau de moins de 0,1 s après la coupe : on ne coupe pas en deux (contrôleur 3/12)
      else groupesST.splice(i, 1, { ...g, fin: suivant.debut }, { ...g, debut: suivant.debut, y: positionY(suivant.sousTitres) });
    }
  }

  // Sons
  const vol = t.volumeBruitages ?? 0.35;
  const sons = [];
  const auto = t.sonsAuto !== false;
  // 1. demandes automatiques (par priorité : calques, punchs, flashs) ; 2. variantes choisies dans l'ordre du temps.
  const demandes = [];
  const absents = new Set();
  const ajouterAuto = (son, tps, gain = 1, coupe = false, dureeFlash = null) => {
    if (!auto || !son) return;
    if (retire(son)) return alertes.push(`son « ${son} » à ${tps.toFixed(2)} s retiré de la banque : ignoré`);
    if (son !== "transition" && !son.startsWith("@") && !sonsDispo.includes(son)) {
      // son automatique absent de la banque (fichier pas encore téléchargé) : on se tait, une alerte suffit
      if (!absents.has(son)) alertes.push(`son automatique « ${son} » absent de banque/banque.json : non posé`);
      absents.add(son);
      return;
    }
    // pas deux bruitages l'un sur l'autre (on compare le moment fort, avant l'avance des transitions)
    if ([...sons, ...demandes].some((s) => Math.abs((s.repere ?? s.t) - tps) < 0.12)) return;
    demandes.push({ son, repere: tps, gain, coupe, dureeFlash });
  };
  enListe(t.sons).forEach((s, k) => {
    const ctx = `son ${k + 1}`;
    if (!sonConnu(s.son)) erreurs.push(`${ctx} : « ${s.son} » inconnu (${listeSons()})`);
    const quand = essai(() => resoudreTemps(s.t, liste, { contexte: ctx }), 0);
    if (retire(s.son)) alertes.push(`${ctx} : « ${s.son} » retiré de la banque, ignoré`);
    else demandes.push({ son: s.son, repere: quand, gain: s.volume ?? 1, coupe: false, manuel: true });
  });
  calques.forEach((c) => {
    if (c.son === false) return;
    const son = c.son ?? (ambiance?.[c.type] ?? SON_CALQUE[c.type]);
    if (c.son && !sonConnu(c.son)) erreurs.push(`calque ${c.type} : son « ${c.son} » inconnu (${listeSons()})`);
    const quand = c.type === "compteur" ? c.debut + (c.defilement ?? 0.8) : c.type === "barre" ? c.debut + (c.barreA ?? 0.35) : c.type === "reve" ? c.debut + 0.24 : c.type === "etiquette" ? c.debut + 0.2 : c.debut;
    ajouterAuto(son, quand);
  });
  // scènes motion : un souffle à l'entrée, puis un petit son par événement de la scène
  calques.filter((c) => c.type === "motion" && c.son !== false).forEach((c) => {
    const d = c.debut;
    ajouterAuto(ambiance?.transition ? "@trans" : "woosh", d, 1, true);
    const cad = c.cadence ?? (c.scene === "liste" ? 0.45 : 0.35);
    if (c.scene === "notifs") (c.items ?? [0, 1, 2, 3]).forEach((_, k) => ajouterAuto(ambiance ? "@notif" : "discord-notif", d + 0.3 + k * cad));
    if (c.scene === "liste") (c.items ?? []).forEach((_, k) => ajouterAuto(c.barre === k ? "nope" : ambiance ? "@clic" : "camera-click", d + 0.25 + k * cad + (c.barre === k ? 0.35 : 0)));
    if (c.scene === "stat") ajouterAuto(ambiance ? "@ding" : "ding", d + (c.defilement ?? 0.9));
    if (c.scene === "regle") ajouterAuto(ambiance ? "@ding" : "ding", d + (c.zoneA ?? 0.4) + 0.6);
    if (c.scene === "document") { ajouterAuto(ambiance ? "@papier" : "camera-click", d + 0.1); if (c.tampon) ajouterAuto(ambiance ? "@impact" : "sourd", d + (c.tamponA ?? 1.0), 1, true); }
  });
  plans.forEach((p) => p.punchs.forEach((x) => ajouterAuto(p.sonPunch, p.debut + x)));
  flashs.forEach((f) => ajouterAuto(f.son, f.t, 1, true, f.duree));
  // « transition » → woosh-grave (flash long) ou la transition douce suivante ; puis l'avance sur la coupe.
  const seuil = t.seuilWooshGrave ?? SEUIL_GRAVE;
  const douces = TRANSITIONS_DOUCES.filter((n) => sonsDispo.includes(n));
  let rangDouce = 0;
  let derniereDouce = null;
  demandes.sort((a, b) => a.repere - b.repere);
  for (const d of demandes) {
    let nom = d.son;
    if (d.son === "transition" && ambiance?.transition) {
      // une coupe sur 4 environ : un petit « pop » de notification au lieu d'un souffle (variété)
      const pop = ambiance.popTous && familles.notif && hasard() < 1 / ambiance.popTous;
      nom = (d.dureeFlash ?? 0) >= seuil && familles.impact ? tirer("impact") : pop ? tirer("notif") : tirer(ambiance.transition.slice(1));
    } else if (typeof nom === "string" && nom.startsWith("@")) {
      nom = tirer(nom.slice(1));
    } else if (d.son === "transition") {
      if ((d.dureeFlash ?? 0) >= seuil) nom = "woosh-grave";
      else {
        nom = douces[rangDouce++ % douces.length];
        if (nom === derniereDouce && douces.length > 1) nom = douces[rangDouce++ % douces.length];
      }
    }
    if (douces.includes(nom)) derniereDouce = nom; // un son forcé compte aussi, pour ne pas l'entendre deux fois de suite
    const b = banque[nom];
    const avance = d.coupe ? (b ? b.avance ?? 0 : AVANCE_SON[nom] ?? 0) : 0;
    const gain = b ? b.volume ?? 1 : GAIN_SON[nom] ?? 1;
    sons.push({ t: Math.max(0, d.repere - avance), son: nom, src: b ? b.src : `sons/${nom}.wav`, volume: vol * gain * d.gain, auto: !d.manuel });
  }
  sons.sort((a, b) => a.t - b.t);
  // Sons tendance : 2-3 par vidéo au plus (minecraft-cave en ouverture ne compte pas).
  const tendance = sons.filter((x) => SONS_TENDANCE.includes(x.son) && !(x.son === "minecraft-cave" && x.t < 1.5));
  if (tendance.length > TENDANCE_MAX)
    alertes.push(`${tendance.length} sons tendance (${tendance.map((x) => `${x.son} ${x.t.toFixed(1)} s`).join(", ")}) : 2-3 par vidéo max, sinon ils ne font plus rire`);

  // Vérifications de fin
  [...calques, ...flashs.map((f) => ({ ...f, debut: f.t, type: "flash" })), ...sons.map((s) => ({ ...s, debut: s.t, type: `son ${s.son}` }))].forEach((x) => {
    if (x.debut > duree) alertes.push(`${x.type} à ${x.debut.toFixed(2)} s : après la fin de la vidéo (${duree.toFixed(2)} s)`);
  });

  const total = jusqua ? Math.min(duree, jusqua) : duree;
  const garder = (debut) => debut < total;
  return {
    erreurs,
    alertes,
    props: {
      fps: FPS,
      duree: total,
      voix: t.voix ? { src: media(t.voix), volume: t.volumeVoix ?? 1 } : null,
      plans: plans.filter((p) => garder(p.debut)).map((p) => ({ ...p, fin: Math.min(p.fin, total) })),
      flashs: flashs.filter((f) => garder(f.t)),
      calques: calques.filter((c) => garder(c.debut)),
      sousTitres: { police: reglST.police, taille: reglST.taille, actif: reglST.actif ? couleur(reglST.actif) : null, groupes: groupesST.filter((g) => garder(g.debut)) },
      sons: sons.filter((x) => garder(x.t)),
      zones: Boolean(options.zones),
    },
    liste,
  };
};
