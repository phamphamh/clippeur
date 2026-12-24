import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile, useVideoConfig } from "remotion";
import { CalqueAbsolu, CalqueVue } from "./composants/Calques";
import { AVANCE_FLASH, Flash } from "./composants/Flash";
import { Plan } from "./composants/Plan";
import { SousTitres } from "./composants/SousTitres";
import { ZONE, s2f } from "./regles";
import type { Donnees } from "./types";

// Ordre des couches : plans → flashs → calques → sous-titres. Puis la voix et les bruitages.
export const Montage: React.FC<Donnees> = (d) => {
  const { fps } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      {d.plans.map((p, i) => {
        const de = s2f(p.debut, fps);
        return (
          <Sequence key={`p${i}`} from={de} durationInFrames={Math.max(1, s2f(p.fin, fps) - de)} premountFor={fps}>
            <Plan p={p} />
          </Sequence>
        );
      })}
      {d.flashs.map((f, i) => (
        <Sequence key={`f${i}`} from={f.fondu ? s2f(f.t - f.fondu.entree, fps) : s2f(f.t, fps) - AVANCE_FLASH}
          durationInFrames={f.fondu ? Math.max(2, s2f(f.duree, fps)) + 1 : AVANCE_FLASH + Math.max(1, s2f(f.duree, fps)) + 1}>
          <Flash duree={f.duree} couleur={f.couleur} fondu={f.fondu} />
        </Sequence>
      ))}
      {d.calques.map((c, i) => {
        const de = s2f(c.debut, fps);
        return (
          <Sequence key={`c${i}`} from={de} durationInFrames={Math.max(1, s2f(c.fin, fps) - de)} premountFor={fps}>
            <CalqueAbsolu>
              <CalqueVue c={c} police={d.sousTitres.police} />
            </CalqueAbsolu>
          </Sequence>
        );
      })}
      <SousTitres groupes={d.sousTitres.groupes} police={d.sousTitres.police} taille={d.sousTitres.taille} actif={d.sousTitres.actif} />
      {d.voix ? <Audio src={staticFile(d.voix.src)} volume={d.voix.volume} /> : null}
      {d.sons.map((s, i) => (
        <Sequence key={`s${i}`} from={s2f(s.t, fps)} layout="none">
          <Audio src={staticFile(s.src)} volume={s.volume} />
        </Sequence>
      ))}
      {d.zones ? (
        <div style={{ position: "absolute", left: ZONE.gauche, top: ZONE.haut, width: ZONE.droite - ZONE.gauche, height: ZONE.bas - ZONE.haut, border: "4px dashed rgba(255,0,255,0.8)" }} />
      ) : null}
    </AbsoluteFill>
  );
};
