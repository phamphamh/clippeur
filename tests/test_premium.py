import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import premium  # noqa: E402


def lv(spec, t0=0.0, step=0.02):
    """'PP..PP' -> niveaux : P = parole (-18 dB), . = silence (-60 dB)."""
    return [(round(t0 + i * step, 3), -18.0 if c == "P" else -60.0) for i, c in enumerate(spec)]


class KeepSegments(unittest.TestCase):
    def test_removes_long_pause_with_margins(self):
        # parole 0-0.98, blanc 1.00-1.58 (0.6 s), parole 1.60-2.0
        levels = lv("P" * 50 + "." * 30 + "P" * 20)
        segs = premium.keep_segments(levels, 0.0, 2.0)
        self.assertEqual(segs, [(0.0, 1.06), (1.54, 2.0)])

    def test_keeps_short_breath(self):
        levels = lv("P" * 50 + "." * 6 + "P" * 20)       # 0.12 s : on garde
        self.assertEqual(premium.keep_segments(levels, 0.0, 1.52), [(0.0, 1.52)])

    def test_trailing_silence_is_cut(self):
        levels = lv("P" * 50 + "." * 50)
        self.assertEqual(premium.keep_segments(levels, 0.0, 2.0), [(0.0, 1.06)])

    def test_quiet_recording_keeps_soft_words(self):
        # épisode enregistré 12 dB plus bas (Mindful Podcast, 11/11) : la voix tourne vers -30 dB,
        # un mot plus doux à -40 dB ne doit pas être pris pour un blanc
        levels = [(round(i * 0.02, 3), -30.0 if i < 50 else -40.0 if i < 80 else -30.0) for i in range(100)]
        self.assertEqual(premium.keep_segments(levels, 0.0, 2.0), [(0.0, 2.0)])

    def test_quiet_recording_still_cuts_real_silence(self):
        levels = [(round(i * 0.02, 3), -30.0 if i < 50 or i >= 80 else -75.0) for i in range(100)]
        self.assertEqual(premium.keep_segments(levels, 0.0, 2.0), [(0.0, 1.06), (1.54, 2.0)])

    def test_soft_word_inside_transcribed_word_is_kept(self):
        # voix forte puis un mot dit bas (-48 dB, sous le seuil de -40) que whisper a entendu : gardé
        levels = [(round(i * 0.02, 3), -20.0 if i < 50 or i >= 80 else -48.0) for i in range(100)]
        words = [{"t": "under", "s": 1.0, "e": 1.6}]
        self.assertEqual(premium.keep_segments(levels, 0.0, 2.0, words=words), [(0.0, 2.0)])

    def test_silence_between_words_still_cut(self):
        levels = lv("P" * 50 + "." * 30 + "P" * 20)
        words = [{"t": "a", "s": 0.0, "e": 0.98}, {"t": "b", "s": 1.6, "e": 2.0}]
        self.assertEqual(premium.keep_segments(levels, 0.0, 2.0, words=words), [(0.0, 1.06), (1.54, 2.0)])

    def test_loud_recording_unchanged(self):
        # 2B1C : voix forte, le seuil reste -35 dB comme avant
        levels = [(round(i * 0.02, 3), -10.0 if i < 50 or i >= 80 else -38.0) for i in range(100)]
        self.assertEqual(premium.keep_segments(levels, 0.0, 2.0), [(0.0, 1.06), (1.54, 2.0)])


class Remap(unittest.TestCase):
    segs = [(10.0, 11.0), (12.0, 13.5)]

    def test_inside(self):
        self.assertEqual(premium.remap(10.5, self.segs), 0.5)
        self.assertEqual(premium.remap(12.25, self.segs), 1.25)

    def test_in_cut_snaps_to_next(self):
        self.assertEqual(premium.remap(11.5, self.segs), 1.0)

    def test_subtract_skip(self):
        self.assertEqual(premium.subtract([(0.0, 10.0)], [(3.0, 6.0)]), [(0.0, 3.0), (6.0, 10.0)])
        self.assertEqual(premium.subtract([(0.0, 2.0), (4.0, 8.0)], [(1.0, 5.0)]), [(0.0, 1.0), (5.0, 8.0)])

    def test_skip_ranges(self):
        words = [{"t": t, "s": float(i), "e": i + 0.5} for i, t in
                 enumerate("this is fascinating to see guys he's big he's a big strong guy obviously".split())]
        holes = premium.skip_ranges(words, [{"from": "to see guys", "to": "he's a big strong guy"}])
        self.assertEqual(holes, [(2.98, 7.94)])                  # « he's » n°2 gardé

    def test_quietest(self):
        levels = [(9.80, -20.0), (9.86, -48.0), (9.92, -25.0), (10.0, -18.0)]
        self.assertEqual(premium.quietest(levels, 10.0), 9.86)

    def test_find_phrase_glued_or_split(self):
        import clip
        w = [{"t": x} for x in "I did that boot camp and".split()]
        self.assertEqual(clip.find_phrase(w, "I did that bootcamp"), 0)
        w2 = [{"t": x} for x in "so I did that bootcamp and".split()]
        self.assertEqual(clip.find_phrase(w2, "I did that boot camp"), 1)
        self.assertIsNone(clip.find_phrase(w2, "I did this"))

    def test_skipped_keys(self):
        words = [{"t": t, "s": float(i)} for i, t in enumerate("laid thank you brother thank you and me".split())]
        keys = premium.skipped_keys(words, [{"from": "thank you brother", "to": "and me"}])
        self.assertEqual(sorted(k[1] for k in keys), [1.0, 2.0, 3.0, 4.0, 5.0])

    def test_cut_points(self):
        self.assertEqual(premium.cut_points(self.segs), [1.0])


TOM, BERT = 0.24, 0.76


def split_samples(talkers, step=0.2):
    """talkers : qui parle à chaque échantillon ('T' / 'B') → échantillons d'écran partagé."""
    out = []
    for i, who in enumerate(talkers):
        open_ = 0.18 if i % 2 else 0.02                      # la bouche de celui qui parle bouge
        tom = [TOM, 0.4, 0.15, 0.27, open_ if who == "T" else 0.05]
        bert = [BERT, 0.4, 0.15, 0.27, open_ if who == "B" else 0.05]
        out.append((round(i * step, 3), [tom, bert]))
    return out


def grid_samples(talkers, step=0.2):
    """Grille 2×2 (visio à 4) : talkers = case qui parle à chaque échantillon (0 HG, 1 HD, 2 BG, 3 BD)."""
    centres = [(0.28, 0.28), (0.74, 0.23), (0.25, 0.70), (0.73, 0.77)]
    out = []
    for i, who in enumerate(talkers):
        open_ = 0.18 if i % 2 else 0.02
        out.append((round(i * step, 3), [[x, y, 0.1, 0.18, open_ if k == who else 0.04]
                                         for k, (x, y) in enumerate(centres)]))
    return out


class Grid(unittest.TestCase):
    def test_grid_always_stacks_two_whole_cells(self):
        track = premium.speaker_track(grid_samples([2] * 20))
        self.assertEqual(len(track), 1)
        t0, t1, cx, split, pile = track[0]
        self.assertEqual(pile[2], "grille")
        self.assertIn((0.25, 0.70), pile[:2])                 # celui qui parle (bas gauche) est à l'écran

    def test_grid_pair_follows_speaker_in_grid_order(self):
        cells = [(0.28, 0.28), (0.74, 0.23), (0.25, 0.70), (0.73, 0.77)]
        talkers = [0] * 15 + [3] * 15 + [1] * 15
        track = premium.speaker_track(grid_samples(talkers))
        for t0, t1, cx, split, pile in track:                 # chaque plan montre celui qui parle
            for i, who in enumerate(talkers):
                if t0 <= i * 0.2 < t1:
                    self.assertIn(cells[who], pile[:2])
            key = [(y >= 0.5, x >= 0.5) for x, y in pile[:2]]
            self.assertLess(key[0], key[1])                   # ordre de la grille : jamais inversé

    def test_grid_conversation_between_two_keeps_one_pair(self):
        track = premium.speaker_track(grid_samples([0] * 15 + [3] * 15 + [0] * 15))
        self.assertEqual(len(track), 1)

    def test_grid_short_interjection_keeps_pair(self):
        track = premium.speaker_track(grid_samples([0] * 15 + [1] * 4 + [0] * 15))
        self.assertEqual(len(track), 1)

    def test_grid_plan_keeps_cells(self):
        track = premium.speaker_track(grid_samples([0] * 15 + [3] * 15 + [1] * 15))
        plans = premium.build_plans(track, [], [], 9.0)
        self.assertEqual(len(plans), len(track))
        self.assertGreater(len(plans), 1)
        self.assertTrue(all(p["grille"] and p["pileHauteur"] == 0.49 for p in plans))
        self.assertTrue(all("_pile" not in p for p in plans))


class ManualCells(unittest.TestCase):
    def setUp(self):
        self.samples = grid_samples([0] * 30)
        self.centres = premium.cell_centres(self.samples)
        self.track = premium.speaker_track(self.samples)

    def test_manual_pair_replaces_detection(self):
        track = premium.apply_cases(self.track, [(0.0, "bg", "bd")], self.centres)
        self.assertEqual(track[0][4], ((0.25, 0.70), (0.73, 0.77), "grille"))

    def test_change_at_word_and_four_bands(self):
        track = premium.apply_cases(self.track, [(0.0, "bg", "bd"), (3.0, "hg", "hd", "bg", "bd")], self.centres)
        self.assertEqual([round(t[0], 1) for t in track], [0.0, 3.0])
        self.assertEqual(len(track[1][4]), 5)
        plans = premium.build_plans(track, [], [], 6.0)
        self.assertEqual([len(p["pile"]) for p in plans], [2, 4])
        self.assertEqual(plans[1]["pileHauteur"], 0.385)

    def test_unknown_cell_stops(self):
        with self.assertRaises(SystemExit):
            premium.apply_cases(self.track, [(0.0, "bg", "xx")], self.centres)


class SubtitlePlace(unittest.TestCase):
    def test_middle_when_free(self):
        self.assertEqual(premium.subtitle_y([(0.1, 0.3)]), 0.5)

    def test_moves_off_the_mouth(self):
        y = premium.subtitle_y([(0.35, 0.53)])                 # yeux → menton sur le milieu
        self.assertTrue(y - premium.SUB_HALF >= 0.53 or y + premium.SUB_HALF <= 0.35)

    def test_solo_cell_face_box(self):
        samples = grid_samples([2] * 10)
        plan = {"debut": 0, "fin": 2, "pile": [{"cx": 0.25, "cy": 0.76}], "grille": True, "pileHauteur": 0.49}
        (a, b), = premium.face_boxes(plan, samples)
        self.assertLess(a, 0.5)
        self.assertGreater(b, 0.4)                             # visage (case bas gauche) vers le milieu
        y = premium.subtitle_y([(a, b)])
        self.assertTrue(y - premium.SUB_HALF >= b or y + premium.SUB_HALF <= a)

    def test_illustration_has_no_face(self):
        self.assertEqual(premium.face_boxes({"debut": 0, "fin": 1, "_illustration": True}, grid_samples([0] * 5)), [])


class ReplacePhrase(unittest.TestCase):
    def mots(self, txt):
        return [{"mot": w, "debut": float(i), "fin": i + 0.9} for i, w in enumerate(txt.split())]

    def test_replace_keeps_span(self):
        out = premium.replace_phrase(self.mots("NON, MAIS PEUT-ÊTRE QUE TU AS OK."), "peut-être que tu as", "maybe it's too rough")
        self.assertEqual([w["mot"] for w in out], ["NON,", "MAIS", "MAYBE", "IT'S", "TOO", "ROUGH", "OK."])
        self.assertEqual(out[2]["debut"], 2.0)
        self.assertAlmostEqual(out[5]["fin"], 5.9)

    def test_empty_removes(self):
        out = premium.replace_phrase(self.mots("A C'EST LE BURGER B"), "c'est le burger", "")
        self.assertEqual([w["mot"] for w in out], ["A", "B"])

    def test_missing_is_ignored(self):
        mots = self.mots("A B")
        self.assertEqual(premium.replace_phrase(mots, "x y", "z"), mots)


class VoiceChanges(unittest.TestCase):
    PLACES = {"A": "hd", "I": "bg", "M": "bd", "R": "hg"}

    def qui(self, seq, sc=0.8, d=0.08):
        return [(i * 0.5 + 0.25, n, 0.3 if n == "?" else sc, d) for i, n in enumerate(seq)]

    def test_weak_blip_is_ignored(self):
        q = self.qui("IIIIIIIIII") + [(5.25 + i * 0.5, "M", 0.7, 0.02) for i in range(3)] + \
            [(6.75 + i * 0.5, "I", 0.8, 0.08) for i in range(8)]
        self.assertEqual(premium.voice_changes(q, self.PLACES), [(0.0, "bg")])

    def test_clear_short_reply_shows_both(self):
        out = premium.voice_changes(self.qui("IIIIIIIIIIMMMIIIIIIIIII"), self.PLACES)
        self.assertIn(("bd", "bg"), [tuple(c[1:]) for c in out])

    def test_monologue_is_solo(self):
        self.assertEqual(premium.voice_changes(self.qui("AAAAAAAAIIIIIIIIII"), self.PLACES),
                         [(0.0, "hd"), (4.0, "bg")])

    def test_quick_exchange_shows_both(self):
        out = premium.voice_changes(self.qui("IIIIIIIIIIMMMMIIIIIIIIII"), self.PLACES)
        self.assertIn(("bd", "bg"), [tuple(c[1:]) for c in out])

    def test_laughter_shows_four(self):
        out = premium.voice_changes(self.qui("IIIIIIII??????IIIIIIII"), self.PLACES)
        self.assertIn(("hg", "hd", "bg", "bd"), [tuple(c[1:]) for c in out])


class FollowFaces(unittest.TestCase):
    def test_band_follows_face_during_plan(self):
        samples = [(t / 5, [[0.70, 0.22, 0.1, 0.18, 0.02], [0.25, 0.70, 0.1, 0.18, 0.02],
                            [0.28, 0.28, 0.1, 0.18, 0.02]]) for t in range(10)]
        plan = {"debut": 0, "fin": 2, "grille": True, "pile": [{"cx": 0.75, "cy": 0.29}]}
        premium.follow_faces(plan, samples)
        self.assertEqual(plan["pile"][0]["cx"], 0.70)
        self.assertAlmostEqual(plan["pile"][0]["cy"], 0.28)


class Framing(unittest.TestCase):
    def test_crop_position(self):
        self.assertEqual(premium.crop_position(0.5), 0.5)
        self.assertEqual(premium.crop_position(0.0), 0.0)     # bord : on ne sort pas de l'image
        self.assertEqual(premium.crop_position(1.0), 1.0)

    def test_split_screen_long_turn_goes_full_screen(self):
        track = premium.speaker_track(split_samples("B" * 20))          # Bert parle 4 s
        self.assertEqual(len(track), 1)
        self.assertEqual(track[0][2], BERT)
        self.assertTrue(track[0][3])
        self.assertIsNone(track[0][4])

    def test_quick_exchange_stacks_both(self):
        # 1 s Tom, 1 s Bert, 1 s Tom, 1 s Bert : échange rapide → écran coupé en deux
        track = premium.speaker_track(split_samples("TTTTTBBBBBTTTTTBBBBB"))
        self.assertEqual(len(track), 1)
        self.assertEqual(track[0][4], ((TOM, 0.4), (BERT, 0.4)))      # Tom (gauche) en haut

    def test_both_mouths_moving_stays_stacked(self):
        # Bert rit pendant que Tom parle : les deux bouches bougent → pas net → écran coupé
        samples = []
        for i in range(20):
            m = 0.18 if i % 2 else 0.02
            samples.append((round(i * 0.2, 3), [[TOM, 0.4, 0.15, 0.27, m], [BERT, 0.4, 0.15, 0.27, 0.2 - m]]))
        self.assertIsNotNone(premium.speaker_track(samples)[0][4])

    def test_exchange_then_monologue(self):
        track = premium.speaker_track(split_samples("TTTTTBBBBB" + "T" * 20))
        # l'écran coupé tient pendant l'échange (et le court flou de la bascule), puis plein écran sur Tom
        self.assertEqual([t[4] is not None for t in track], [True, False])
        self.assertTrue(2.0 <= track[0][1] <= 2.8)
        self.assertEqual(track[1][2], TOM)

    def test_solo_shots_and_no_face(self):
        samples = [(0.0, [[0.48, 0.3, 0.15, 0.27, 0.1]]), (0.2, [[0.48, 0.3, 0.15, 0.27, 0.1]]),
                   (0.4, []), (0.6, [[0.48, 0.3, 0.15, 0.27, 0.1]])]
        self.assertEqual(premium.speaker_track(samples), [(0.0, 0.8, 0.48, False, None)])

    def test_switch_exactly_on_camera_cut(self):
        # écran partagé (Tom parle) jusqu'à 3.0, puis Tom seul à l'image (x 0.47) : bascule pile à 3.0
        samples = split_samples("T" * 15) + [(round(3.0 + i * 0.2, 3), [[0.47, 0.3, 0.15, 0.27, 0.1]])
                                             for i in range(5)]
        track = premium.speaker_track(samples, scenes=[3.0])
        self.assertEqual([(a, b, round(c, 2), sp) for a, b, c, sp, _ in track],
                         [(0.0, 3.0, TOM, True), (3.0, 4.0, 0.47, False)])

    def test_flicker_in_solo_shot(self):
        a, b = 0.3, 0.7
        samples = [(i * 0.2, [[a if i != 3 else b, 0.4, 0.1, 0.2, 0.1]]) for i in range(10)]
        self.assertEqual(len(premium.speaker_track(samples)), 1)


class BrollWindow(unittest.TestCase):
    def test_starts_before_word_and_leaves_after(self):
        self.assertEqual(premium.broll_window({"debut": 10.0, "fin": 10.4}), (9.75, 10.75))

    def test_minimum_length(self):
        self.assertEqual(premium.broll_window({"debut": 10.0, "fin": 10.1}), (9.75, 10.65))

    def test_clip_start(self):
        self.assertEqual(premium.broll_window({"debut": 0.1, "fin": 0.5})[0], 0.0)


class StackedPlans(unittest.TestCase):
    def test_pile_plan(self):
        pile = ((TOM, 0.4), (BERT, 0.4))
        plans = premium.build_plans([(0.0, 2.0, 0.5, True, pile), (2.0, 4.0, BERT, True, None)], [1.0], [], 4.0)
        self.assertEqual(plans[0]["pile"], [{"cx": TOM, "cy": 0.46}, {"cx": BERT, "cy": 0.46}])
        self.assertEqual((plans[0]["debut"], plans[0]["fin"]), (0.0, 2.0))   # une coupe n'éclate pas l'écran coupé
        self.assertNotIn("pile", plans[1])


class Hook(unittest.TestCase):
    def test_wrap(self):
        self.assertEqual(premium.wrap_hook("NFL star Jason Kelce vs *SUMO WRESTLERS*"),
                         "NFL star Jason Kelce\nvs *SUMO WRESTLERS*")

    def test_orange_group_never_split(self):
        out = premium.wrap_hook("BERT THINKS HIS LEGS ARE HOTTER THAN *HIS WIFE'S*")
        self.assertTrue(all(line.count("*") % 2 == 0 for line in out.split("\n")))
        self.assertIn("*HIS WIFE'S*", out)

    def test_split_dashes(self):
        out = premium.split_dashes([{"t": "pick--if", "s": 1.0, "e": 1.6}])
        self.assertEqual([(w["t"], w["s"]) for w in out], [("pick", 1.0), ("if", 1.4)])

    def test_trailing_dashes(self):
        self.assertEqual(premium.split_dashes([{"t": "pick--", "s": 1.0, "e": 1.3}])[0]["t"], "pick")

    def test_keeps_manual_breaks(self):
        self.assertEqual(premium.wrap_hook("a b\nc"), "a b\nc")


class BuildPlans(unittest.TestCase):
    def test_jump_cuts_alternate_zoom_and_broll_overlays(self):
        track = [(0.0, 6.0, 0.5, False, None)]
        plans = premium.build_plans(track, [2.0, 4.0], [{"t0": 3.0, "t1": 3.5, "fichier": "b.mp4"}], 6.0)
        kinds = [(p["fichier"], p["debut"], p["fin"]) for p in plans]
        self.assertEqual(kinds, [("rush.mp4", 0.0, 2.0), ("rush.mp4", 2.0, 3.0), ("b.mp4", 3.0, 3.5),
                                 ("rush.mp4", 3.5, 4.0), ("rush.mp4", 4.0, 6.0)])
        rush = [p for p in plans if p["fichier"] == "rush.mp4"]
        self.assertTrue(all(p["depuis"] == p["debut"] for p in rush))   # le son et l'image restent calés
        zooms = ["punch" in p for p in rush]
        self.assertEqual(zooms, [False, True, False, True])

    def test_no_gap_between_plans(self):
        br = {"t0": 1.0, "t1": 1.99, "fichier": "b.mp4"}
        plans = premium.build_plans([(0.0, 4.0, 0.5, False, None)], [2.0], [br], 4.0)
        for x, y in zip(plans, plans[1:]):
            self.assertAlmostEqual(x["fin"], y["debut"])

    def test_long_broll_keeps_running_across_cuts(self):
        # extrait de 2 s (depuis 65 s) traversé par une coupe à 2.0 : une seule vidéo qui continue
        br = {"t0": 1.0, "t1": 3.0, "fichier": "kelce.mp4", "depuis": 65}
        plans = premium.build_plans([(0.0, 4.0, 0.5, False, None)], [2.0], [br], 4.0)
        b = [p for p in plans if p["fichier"] == "kelce.mp4"]
        self.assertEqual([(p["debut"], p["fin"], p["depuis"]) for p in b], [(1.0, 3.0, 65)])


if __name__ == "__main__":
    unittest.main()
