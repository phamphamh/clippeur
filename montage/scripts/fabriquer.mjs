// Une commande = une vidéo :  npm run video -- ../videos/01/timeline.json [--jusqua 10.8] [--zones] [--verifier]
// 1. lit la timeline + le minutage, vérifie tout (fichiers, temps, mots cités, couleurs)
// 2. publie les médias dans public/media/<nom>/ (liens, pas de copie)
// 3. fabrique les bruitages, rend le MP4 1080×1920 30 i/s H.264 dans <dossier de la timeline>/sortie/
// 4. sort les images de contrôle (planche toutes les 0,5 s + moments clés, zone sûre dessinée)
import { execFileSync, spawnSync } from "node:child_process";
import { copyFileSync, existsSync, linkSync, mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { basename, dirname, extname, isAbsolute, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { preparer } from "../src/preparer.mjs";

const racine = join(dirname(fileURLToPath(import.meta.url)), "..");
const args = process.argv.slice(2);
const option = (nom) => {
  const i = args.indexOf(nom);
  return i >= 0 ? args[i + 1] : undefined;
};
const fichier = args.find((a, i) => !a.startsWith("--") && args[i - 1] !== "--jusqua");
if (!fichier) {
  console.error("Usage : npm run video -- ../videos/01/timeline.json [--jusqua 10.8] [--zones] [--verifier]");
  process.exit(1);
}
const base = process.env.INIT_CWD ?? process.cwd();
const chemin = [resolve(base, fichier), resolve(process.cwd(), fichier)].find(existsSync);
if (!chemin) {
  console.error(`✗ timeline introuvable : ${fichier}`);
  process.exit(1);
}
const dossierTimeline = dirname(chemin);
let t;
try {
  t = JSON.parse(readFileSync(chemin, "utf8"));
} catch (e) {
  console.error(`✗ ${chemin} n'est pas un JSON valide : ${e.message}`);
  process.exit(1);
}
const nom = t.nom ?? basename(chemin, ".json");
const jusqua = option("--jusqua") != null ? Number(option("--jusqua")) : null;
if (jusqua != null && !(jusqua > 0)) {
  console.error("✗ --jusqua attend un nombre de secondes (ex. --jusqua 10.8)");
  process.exit(1);
}
const absolu = (c) => (isAbsolute(c) ? c : resolve(dossierTimeline, c));

// ---- 1. Minutage ----
if (!t.minutage) {
  console.error("✗ la timeline doit indiquer \"minutage\" (fichier { mots: [{mot, debut, fin}] })");
  process.exit(1);
}
let minutage;
try {
  minutage = JSON.parse(readFileSync(absolu(t.minutage), "utf8"));
} catch (e) {
  console.error(`✗ minutage illisible (${absolu(t.minutage)}) : ${e.message}`);
  process.exit(1);
}

// ---- 2. Médias publiés pour Remotion ----
const dossierMedia = join(racine, "public", "media", nom);
rmSync(dossierMedia, { recursive: true, force: true });
mkdirSync(dossierMedia, { recursive: true });
const manquants = [];
const publies = new Map();
const media = (c) => {
  const source = absolu(c);
  if (publies.has(source)) return publies.get(source);
  const cible = `${publies.size + 1}-${basename(source).replace(/[^\w.-]/g, "_")}`;
  const publie = `media/${nom}/${cible}`;
  publies.set(source, publie);
  if (!existsSync(source)) {
    manquants.push(c);
    return publie;
  }
  try {
    linkSync(source, join(dossierMedia, cible));
  } catch {
    copyFileSync(source, join(dossierMedia, cible));
  }
  return publie;
};
const durees = new Map();
const dureeMedia = (c) => {
  const source = absolu(c);
  if (!existsSync(source)) return null;
  if (!durees.has(source)) {
    try {
      const out = execFileSync("ffprobe", ["-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", source]).toString().trim();
      durees.set(source, Number(out) || null);
    } catch {
      durees.set(source, null);
    }
  }
  return durees.get(source);
};

// Banque de bruitages téléchargés (banque/banque.json) : chaque son est utilisable par son nom.
const erreursBanque = [];
const banque = [];
const cheminBanque = join(racine, "banque", "banque.json");
if (existsSync(cheminBanque)) {
  let liste = [];
  try {
    liste = JSON.parse(readFileSync(cheminBanque, "utf8")).sons ?? [];
  } catch (e) {
    erreursBanque.push(`banque/banque.json illisible : ${e.message}`);
  }
  const fabriques = ["woosh", "woosh-grave", "sourd", "nope", "transition"];
  liste.forEach((b, k) => {
    const ctx = `banque/banque.json, son ${k + 1}${b.nom ? ` (${b.nom})` : ""}`;
    if (!b.nom || !/^[a-z0-9-]+$/.test(b.nom)) return erreursBanque.push(`${ctx} : "nom" manquant ou invalide (minuscules, chiffres, tirets)`);
    if (fabriques.includes(b.nom) || banque.some((x) => x.nom === b.nom)) return erreursBanque.push(`${ctx} : le nom existe déjà`);
    const fichierSon = join(racine, "banque", b.fichier ?? "");
    if (!b.fichier || !existsSync(fichierSon)) return erreursBanque.push(`${ctx} : fichier introuvable (${b.fichier ?? "?"})`);
    if (!b.source || !b.licence) erreursBanque.push(`${ctx} : "source" et "licence" sont obligatoires`);
    banque.push({ nom: b.nom, src: media(fichierSon), volume: b.volume ?? 1, avance: b.avance ?? 0, famille: b.famille ?? null });
  });
}

const { erreurs, alertes, props } = preparer(t, minutage, { media, dureeMedia, jusqua, banque, zones: args.includes("--zones") });
erreurs.push(...erreursBanque);
manquants.forEach((m) => erreurs.push(`fichier introuvable : ${m} (cherché dans ${dossierTimeline})`));
if (t.voix) {
  const dv = dureeMedia(t.voix);
  if (dv && props.duree > dv + 0.6 && !jusqua) alertes.push(`la vidéo (${props.duree.toFixed(1)} s) dure plus que la voix (${dv.toFixed(1)} s)`);
}
alertes.forEach((a) => console.warn("⚠", a));
if (erreurs.length) {
  erreurs.forEach((e) => console.error("✗", e));
  process.exit(1);
}
console.log(
  `${nom} : ${props.duree.toFixed(2)} s${jusqua ? ` (coupée à ${jusqua} s)` : ""}, ${props.plans.length} plans, ${props.flashs.length} flashs, ` +
    `${props.calques.length} calques, ${props.sousTitres.groupes.length} sous-titres, ${props.sons.length} bruitages`,
);

// Le déroulé des sous-titres, pour vérifier la synchro à l'oreille.
const sortie = join(dossierTimeline, "sortie");
mkdirSync(sortie, { recursive: true });
writeFileSync(
  join(sortie, `${nom}.sous-titres.txt`),
  props.sousTitres.groupes.map((g) => `${g.debut.toFixed(2)} → ${g.fin.toFixed(2)}  ${g.mots.map((m) => m.texte).join(" ")}`).join("\n") + "\n",
);
// Le journal des bruitages posés (temps, nom, volume), aussi affiché.
const journal = props.sons.map((x) => `${x.t.toFixed(2).padStart(6)} s  ${x.son.padEnd(12)} vol ${x.volume.toFixed(2)}`);
writeFileSync(join(sortie, `${nom}.sons.txt`), journal.join("\n") + "\n");
console.log("bruitages posés :\n" + journal.map((l) => "  " + l).join("\n"));
mkdirSync(join(racine, "out"), { recursive: true });
const fichierProps = join(racine, "out", `${nom}.props.json`);
writeFileSync(fichierProps, JSON.stringify(props, null, 1));
if (args.includes("--verifier")) {
  console.log(`✓ timeline correcte. Données : ${fichierProps}`);
  process.exit(0);
}

// ---- 3. Rendu ----
if (spawnSync("node", [join(racine, "scripts", "sons.mjs")], { stdio: "inherit" }).status !== 0) {
  console.error("✗ bruitages non fabriqués (ffmpeg installé ?)");
  process.exit(1);
}
const mp4 = join(sortie, `${nom}.mp4`);
const debut = Date.now();
const rendu = spawnSync(
  join(racine, "node_modules", ".bin", "remotion"),
  ["render", "src/index.ts", "Montage", mp4, `--props=${fichierProps}`, `--concurrency=${process.env.MONTAGE_CONCURRENCE || 6}`, `--timeout=${process.env.MONTAGE_DELAI || 30000}`,"--log=warn", ...(process.env.MONTAGE_NAVIGATEUR ? [`--browser-executable=${process.env.MONTAGE_NAVIGATEUR}`] : [])],
  { cwd: racine, stdio: "inherit" },
);
if (rendu.status !== 0) {
  console.error("✗ rendu échoué");
  process.exit(rendu.status ?? 1);
}
// Son final plus fort (« trop léger, j'ose pas monter le volume dans TikTok ») :
// +2,8 dB puis limiteur à -1,5 dB → ~-10 LUFS au lieu de ~-11,7, crêtes sous 0 dBFS. L'image est copiée telle quelle.
const brut = join(sortie, `${nom}.brut.mp4`);
renameSync(mp4, brut);
const master = spawnSync("ffmpeg", ["-hide_banner", "-loglevel", "error", "-y", "-i", brut, "-c:v", "copy",
  "-af", "volume=2.8dB,alimiter=limit=0.84:level=false:attack=3:release=50", "-c:a", "aac", "-b:a", "192k", mp4]);
if (master.status !== 0) {
  renameSync(brut, mp4);
  console.error("✗ son final non monté, MP4 gardé tel quel");
} else rmSync(brut);
console.log(`✓ ${mp4} (${((Date.now() - debut) / 1000).toFixed(0)} s de rendu)`);

// ---- 4. Images de contrôle ----
const controle = join(sortie, `${nom}-controle`);
rmSync(controle, { recursive: true, force: true });
mkdirSync(controle);
const ff = (a) => spawnSync("ffmpeg", ["-hide_banner", "-loglevel", "error", "-y", ...a]);
const police = "/System/Library/Fonts/Supplemental/Impact.ttf";
// ffmpeg sans freetype (Homebrew, oct. 2026) n'a pas drawtext : planche sans l'heure plutôt que pas de planche.
const aDrawtext = spawnSync("ffmpeg", ["-hide_banner", "-filters"]).stdout.toString().includes(" drawtext ");
const texteHeure = existsSync(police) && aDrawtext ? `,drawtext=fontfile=${police}:text='%{pts\\:flt}':fontsize=34:fontcolor=yellow:borderw=3:bordercolor=black:x=8:y=8` : "";
// Planche : une image toutes les 0,5 s, zone sûre en cadre magenta.
const colonnes = 6;
const lignes = Math.ceil((props.duree * 2) / colonnes);
ff([
  "-i", mp4, "-vf",
  `fps=2,scale=270:480,drawbox=x=24:y=60:w=196:h=285:color=magenta@0.7:t=2${texteHeure},tile=${colonnes}x${lignes}:padding=4:color=black`,
  "-frames:v", "1", join(controle, "0-planche.png"),
]);
// Moments clés : début de chaque plan, chaque calque, chaque punch.
const instants = [];
props.plans.forEach((p, i) => instants.push([p.debut + 0.25, `plan${i + 1}`], ...p.punchs.map((x) => [p.debut + x + 0.2, `punch`])));
props.calques.forEach((c) => instants.push([c.debut + Math.min(0.6, (c.fin - c.debut) / 2), c.type]));
const choisis = [];
instants
  .filter(([s]) => s < props.duree - 0.03)
  .sort((a, b) => a[0] - b[0])
  .forEach(([s, quoi]) => {
    if (!choisis.length || s - choisis.at(-1)[0] > 0.2) choisis.push([s, quoi]);
  });
choisis.slice(0, 30).forEach(([s, quoi]) => {
  ff([
    "-ss", s.toFixed(3), "-i", mp4, "-frames:v", "1",
    "-vf", "scale=540:960,drawbox=x=48:y=120:w=392:h=570:color=magenta@0.7:t=3",
    join(controle, `${s.toFixed(2).padStart(5, "0")}s-${quoi}.png`),
  ]);
});
console.log(`images de contrôle → ${controle} (zone sûre = cadre magenta)`);
