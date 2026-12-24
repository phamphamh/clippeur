// Fabrique les 4 bruitages retenus avec ffmpeg (rien de téléchargé, rien de versionné) → public/sons/*.wav
// Refait les sons si leur recette change. Usage : npm run sons [-- --forcer]
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const dossier = join(dirname(fileURLToPath(import.meta.url)), "..", "public", "sons");
mkdirSync(dossier, { recursive: true });

const bruit = "(random(0)*2-1)";
// nom → [expression aevalsrc, durée, filtre audio]
const RECETTES = {
  // woosh moyen : transition normale, met de l'énergie (pic vers 0,12 s)
  woosh: [`0.9*${bruit}`, 0.42, "highpass=f=500,lowpass=f=5000,afade=t=in:d=0.12:curve=exp,afade=t=out:st=0.12:d=0.3:curve=exp,volume=2.2"],
  // woosh grave : grosse transition, flash long (≥ 0,3 s)
  "woosh-grave": [`0.8*${bruit}+0.5*sin(2*PI*(95*t-30*t*t))*sin(PI*t/0.6)`, 0.6, "lowpass=f=900,highpass=f=50,afade=t=in:d=0.2:curve=exp,afade=t=out:st=0.2:d=0.4:curve=exp,volume=2.4"],
  // impact sourd, étouffé (à la main)
  sourd: [`0.95*sin(2*PI*(48+40*exp(-t*20))*t)*exp(-t*8)+0.5*${bruit}*exp(-t*25)`, 0.5, "lowpass=f=420,volume=1.6,afade=t=out:st=0.4:d=0.1"],
  // buzzer « raté » : autodérision, carte barrée
  nope: ["0.32*sgn(sin(2*PI*233*t))*lt(t,0.17)+0.32*sgn(sin(2*PI*156*t))*gte(t,0.2)*lt(t,0.5)", 0.55, "lowpass=f=1800,afade=t=out:st=0.45:d=0.08"],
};

const recetteFichier = join(dossier, ".recette.json");
const ancienne = existsSync(recetteFichier) ? readFileSync(recetteFichier, "utf8") : "";
const forcer = process.argv.includes("--forcer");
const anciennes = ancienne ? JSON.parse(ancienne) : {};

let crees = 0;
for (const [nom, [expr, duree, filtre]] of Object.entries(RECETTES)) {
  const sortie = join(dossier, `${nom}.wav`);
  const pareil = JSON.stringify(anciennes[nom]) === JSON.stringify(RECETTES[nom]);
  if (existsSync(sortie) && pareil && !forcer) continue;
  execFileSync("ffmpeg", ["-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", `aevalsrc='${expr}':s=44100:d=${duree}`, "-af", `${filtre},alimiter=limit=0.9`, "-ac", "2", sortie]);
  crees++;
}
// Les sons retirés de la banque sont effacés.
for (const f of readdirSync(dossier)) if (f.endsWith(".wav") && !RECETTES[f.slice(0, -4)]) rmSync(join(dossier, f));
writeFileSync(recetteFichier, JSON.stringify(RECETTES));
console.log(crees ? `bruitages : ${crees} fabriqué(s) dans public/sons/` : "bruitages : à jour");
