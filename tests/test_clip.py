import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import clip  # noqa: E402


def seg(text, a, b):
    return {"text": text, "offsets": {"from": a, "to": b}}


def w(t, s, e):
    return {"t": t, "s": s, "e": e}


class ParseTime(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(clip.parse_t("754.2"), 754.2)
        self.assertEqual(clip.parse_t("12:34.5"), 754.5)
        self.assertEqual(clip.parse_t("1:02:03"), 3723)

    def test_invalid(self):
        for bad in ("abc", "1:2:3:4", "-5"):
            with self.assertRaises(ValueError):
                clip.parse_t(bad)


class MergeWords(unittest.TestCase):
    def test_glues_punctuation_and_suffixes(self):
        words = clip.merge_words([
            seg("", 0, 0), seg(" Have", 0, 300), seg(" you", 300, 500), seg("?", 500, 520),
            seg(" don", 600, 700), seg("'t", 700, 800)])
        self.assertEqual([x["t"] for x in words], ["Have", "you?", "don't"])
        self.assertEqual(words[1]["e"], 0.52)
        self.assertEqual(words[2]["e"], 0.8)

    def test_drops_noise_and_leading_punctuation(self):
        words = clip.merge_words([seg(" [MUSIC]", 0, 900), seg(" -", 900, 950), seg(" Hi.", 950, 1200)])
        self.assertEqual([x["t"] for x in words], ["Hi."])

    def test_empty(self):
        self.assertEqual(clip.merge_words([]), [])


class Window(unittest.TestCase):
    def test_relative_and_clamped(self):
        words = [w("a", 9.0, 9.8), w("b", 9.9, 10.4), w("c", 11, 12), w("d", 19.8, 20.6), w("e", 21, 22)]
        got = clip.window(words, 10, 20)
        self.assertEqual([x["t"] for x in got], ["b", "c"])          # milieu du mot dans le clip
        self.assertEqual(got[0]["s"], 0.0)                            # jamais de temps négatif
        self.assertTrue(all(0 <= x["s"] <= x["e"] <= 10 for x in got))


class Groups(unittest.TestCase):
    def test_breaks_on_count_sentence_and_pause(self):
        words = [w("one", 0, .2), w("two", .2, .4), w("three", .4, .6), w("four.", .6, .8),
                 w("five", .8, 1), w("six", 2, 2.2)]
        got = [[x["t"] for x in g] for g in clip.group_words(words)]
        self.assertEqual(got, [["one", "two", "three"], ["four."], ["five"], ["six"]])

    def test_long_word_alone(self):
        words = [w("homeschooling", 0, 1), w("the", 1, 1.1), w("kid", 1.1, 1.3)]
        got = [[x["t"] for x in g] for g in clip.group_words(words)]
        self.assertEqual(got, [["homeschooling"], ["the", "kid"]])


class Timeline(unittest.TestCase):
    def check(self, ev, dur):
        self.assertEqual(ev[0][0], 0.0)
        times = [t for t, _, _ in ev]
        self.assertEqual(times, sorted(set(times)))                  # strictement croissant
        self.assertTrue(all(0 <= t <= dur for t in times))

    def test_gap_shows_blank(self):
        groups = [[w("a", 1, 1.2), w("b", 1.2, 1.5)], [w("c", 4, 4.5)]]
        ev = clip.timeline(groups, 6)
        self.check(ev, 6)
        self.assertEqual(ev, [(0.0, None, 0), (1, 0, 0), (1.2, 0, 1), (1.8, None, 0),
                              (4, 1, 0), (4.8, None, 0)])

    def test_back_to_back_groups_have_no_blank(self):
        groups = [[w("a", 0, .5)], [w("b", .5, 1)]]
        ev = clip.timeline(groups, 1)
        self.check(ev, 1)
        self.assertEqual([(g, i) for _, g, i in ev], [(0, 0), (1, 0)])

    def test_no_words(self):
        self.assertEqual(clip.timeline([], 5), [(0.0, None, 0)])

    def test_zero_length_words_stay_ordered(self):
        groups = [[w("a", 2, 2), w("b", 2, 2), w("c", 2, 2.4)]]
        self.check(clip.timeline(groups, 3), 3)


class Clean(unittest.TestCase):
    def test_keeps_meaningful_marks(self):
        self.assertEqual(clip.clean("Okay,"), "OKAY")
        self.assertEqual(clip.clean("don't?"), "DON'T?")
        self.assertEqual(clip.clean("$16,705.83."), "$16,705.83")
        self.assertEqual(clip.clean("38.2"), "38.2")

    def test_censor(self):
        c = clip.clean
        self.assertEqual(c("fucking"), "F*CKING")
        self.assertEqual(c("Fuck,"), "F*CK")
        self.assertEqual(c("motherfucker"), "MOTHERF*CKER")
        self.assertEqual(c("shit."), "SH*T")
        self.assertEqual(c("bullshit"), "BULLSH*T")
        self.assertEqual(c("bitch"), "B*TCH")
        self.assertEqual(c("cunt"), "C*NT")
        self.assertEqual(c("ass"), "A*S")
        self.assertEqual(c("asshole"), "A*SHOLE")
        self.assertEqual(c("dumbass"), "DUMBA*S")
        self.assertEqual(c("dick"), "D*CK")
        self.assertEqual(c("cock."), "C*CK")
        self.assertEqual(c("cocktail"), "COCKTAIL")
        # mots innocents qui contiennent les mêmes lettres
        for word in ["class", "pass", "bass", "assistant", "assume", "Dickens",
                     "Scunthorpe", "pussycat", "Shakespeare"]:
            self.assertNotIn("*", c(word), word)
        self.assertEqual(c("cunts?"), "C*NTS?")


if __name__ == "__main__":
    unittest.main()



class FindPhrase(unittest.TestCase):
    words = [w("then", 0, 1), w("we", 1, 2), w("should", 2, 3), w("do", 3, 4), w("it.", 4, 5),
             w("Did", 5, 6), w("you", 6, 7), w("see", 7, 8), w("the", 8, 9)]

    def test_finds_first_word(self):
        self.assertEqual(clip.find_phrase(self.words, "Did you see"), 5)
        self.assertEqual(clip.find_phrase(self.words, "did you, see!"), 5)

    def test_missing(self):
        self.assertIsNone(clip.find_phrase(self.words, "Did you hear"))

    def test_first_speech(self):
        self.assertEqual(clip.first_speech([(1.0, -60), (1.05, -50), (1.1, -18)]), 1.1)
        self.assertEqual(clip.first_speech([(1.0, -20), (1.05, -60)]), 1.0)
        self.assertIsNone(clip.first_speech([(1.0, -60)]))

    def test_dead_air_end(self):
        lv = [(round(i * 0.05, 2), -60 if 8 <= i < 16 else -18) for i in range(24)]
        self.assertEqual(clip.dead_air_end(lv), 0.8)            # blanc 0.4-0.75
        short = [(round(i * 0.05, 2), -60 if 8 <= i < 11 else -18) for i in range(24)]
        self.assertIsNone(clip.dead_air_end(short))              # respiration de 0.15 s

    def test_fix_words(self):
        out = clip.fix_words([w("Kelsey,", 0, 1), w("Kelseys", 1, 2)], {"Kelsey": "Kelce"})
        self.assertEqual([x["t"] for x in out], ["Kelce,", "Kelseys"])


def test_begaiement_le_mot_s_affiche_au_premier_essai():
    import clip
    # mesuré le 14/11 (« I'll enjoy any, any road ») : l'alignement forcé met « any » sur le 2e essai (4,40)
    words = [{"t": "enjoy", "s": 2.87, "e": 3.25}, {"t": "any", "s": 4.40, "e": 4.52}, {"t": "road", "s": 4.60, "e": 4.9}]
    debuts = [(3.67, 0.97), (3.84, 0.17), (4.33, 0.91), (4.61, 0.35)]
    out = clip.regle_begaiement(words, debuts)
    assert [w["s"] for w in out] == [2.87, 3.67, 4.60]


def test_sans_begaiement_rien_ne_bouge():
    import clip
    words = [{"t": "a", "s": 1.0, "e": 1.3}, {"t": "b", "s": 1.35, "e": 1.6}]
    assert [w["s"] for w in clip.regle_begaiement(words, [(1.0, 1.0), (1.35, 0.9)])] == [1.0, 1.35]
