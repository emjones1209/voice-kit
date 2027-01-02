"""Run with: python -m unittest discover tests   (the phonemes tests need kokoro-onnx; they skip without it)."""
import json
import unittest

from voice_kit import lexicon
from voice_kit.heteronyms import choices
from voice_kit.text import speakable


class Lists(unittest.TestCase):
    def test_pronunciations_file(self):
        pairs = json.loads(lexicon.LEXICON_FILE.read_text(encoding="utf-8"), object_pairs_hook=lambda p: p)
        keys = [k for k, _ in pairs]
        self.assertEqual(len(keys), len(set(keys)), "a word is listed twice")
        for word, ipa in pairs:
            if word.startswith("_"):
                continue
            self.assertTrue(word.strip() == word and ipa.strip() == ipa and ipa, word)
            self.assertNotIn("=", ipa, word)

    def test_phonemes_are_ones_kokoro_knows(self):
        try:
            from kokoro_onnx.config import DEFAULT_VOCAB as vocab  # noqa: N811
        except ImportError:
            try:
                import kokoro_onnx
                from pathlib import Path
                vocab = json.loads((Path(kokoro_onnx.__file__).parent / "config.json").read_text())["vocab"]
            except Exception:
                self.skipTest("kokoro-onnx not installed")
        for word, ipa in lexicon.load().items():
            unknown = {c for c in ipa if c not in vocab and c != " "}
            self.assertFalse(unknown, f"{word}: {ipa} has sounds the voice can't say: {unknown}")

    def test_checked_and_fixed_dont_overlap(self):
        both = set(lexicon.load()) & lexicon.load_checked()
        self.assertFalse(both, f"listed as fine and also given a fix: {both}")


class Text(unittest.TestCase):
    def test_years_and_money(self):
        self.assertEqual(speakable("In 1905, $4.90 bought 3.5 pounds."),
                         "In nineteen oh five, 4 dollars and 90 cents bought 3 point 5 pounds.")
        self.assertEqual(speakable("the 1950s"), "The nineteen fifties")
        self.assertEqual(speakable("the early 1900s"), "The early nineteen hundreds")
        self.assertEqual(speakable("M1841 Mountain Howitzer"), "M eighteen forty-one Mountain Howitzer")
        self.assertEqual(speakable("Pope Leo XIV"), "Pope Leo the 14th")

    def test_dollar_or_dollars(self):
        self.assertEqual(speakable("a $10 million contract"), "A 10 million dollar contract")
        self.assertEqual(speakable("a $6.7 million seed round"), "A 6 point 7 million dollar seed round")
        self.assertEqual(speakable("about $396 million more"), "About 396 million dollars more")
        self.assertEqual(speakable("$6.3 billion stolen in"), "6 point 3 billion dollars stolen in")
        self.assertEqual(speakable("approved a $144,000 bid"), "Approved a 144000 dollar bid")
        self.assertEqual(speakable("about $30,000 short"), "About 30000 dollars short")
        self.assertEqual(speakable("the $5,000 he owes"), "The 5000 dollars he owes")
        self.assertEqual(speakable("a $4.90 ticket"), "A 4 dollars and 90 cents ticket")
        self.assertEqual(speakable("$8 million each"), "8 million dollars each")
        self.assertEqual(speakable("$443 million through 2028"), "443 million dollars through twenty twenty-eight")

    def test_context_words(self):
        for text, word, kind in [
            ("Polls close at 8", "close", "verb"), ("at the close of trading", "close", "verb"),
            ("it landed close to homes", "close", None), ("the close race", "close", "noun"),
            ("US officials suspect she fled", "suspect", "verb"), ("gave access to records", "records", "noun"),
            ("its third increase this year", "increase", "noun"), ("a ban on imports", "imports", "noun"),
            ("to import diesel", "import", None), ("a longtime advocate for patients", "advocate", "noun"),
            ("million people live along the coast", "live", "dwell"), ("with live music", "live", None),
            ("The corvette capsized with only its bow visible", "bow", "ship"),
            ("She took a bow", "bow", "ship"), ("a boat, a bow and arrows", "bow", None),
            ("a red bow on the gift", "bow", None), ("the courts present some countries as safe", "present", "verb"),
            ("residents present at the meeting", "present", None), ("its present site", "present", "noun"),
            ("no detectable lead", "lead", "metal"), ("no clear lead", "lead", None)]:
            self.assertEqual({w: k for _, _, w, k in choices(text)}.get(word), kind, text)

    def test_sports_defense(self):
        sports = lambda t: [w for _, _, w, kind in choices(t) if kind == "sports"]
        self.assertEqual(sports("The Tide rushed for two touchdowns, and the defense allowed 87."), ["defense"])
        self.assertEqual(sports("LSU ranks sixth in run defense."), ["defense"])
        self.assertEqual(sports("Players on the offense were not satisfied."), ["offense"])
        self.assertEqual(sports("He questioned the coach and the offense’s play."), ["offense's"])
        for other in ("The Defense Department raised defense spending.", "The coach's defense attorney spoke.",
                      "The coach was charged with sexual offenses.", "The judge called the offense serious.",
                      "Ukraine's air defenses shot down 40 drones."):
            self.assertEqual(sports(other), [], other)

    def test_symbols(self):
        for text, said in {
            "Fined $500,000, payable now": "Fined 500000 dollars, payable now",
            "About £90 million was spent": "About 90 million pounds was spent",
            "A £2 million trial, priced at £8.": "A 2 million pound trial, priced at 8 pounds.",
            "Fined Meta €805 million": "Fined Meta 805 million euros",
            "A limit of 1.5C (2.7F)": "A limit of 1 point 5 degrees Celsius (2 point 7 degrees Fahrenheit)",
            "Class 5C and marker 1C 14": "Class 5C and marker 1C 14",
            "A Shahed-136 and an A-1": "A Shahed 136 and an A-1",
            "The SEC/ACC Challenge": "The SEC ACC Challenge",
            "Tennessee River/Cumberland River": "Tennessee River, Cumberland River",
            "Gov.-elect Tommy Tuberville": "Governor-elect Tommy Tuberville",
            "At Division II, then Division I": "At Division 2, then Division 1",
            "December 15 and 16: the vote": "December 15th and the 16th: the vote",
            "November 3 and 12 others": "November 3rd and 12 others",
        }.items():
            self.assertEqual(speakable(text), said)

    def test_odds_and_sentence_ends(self):
        self.assertEqual(speakable('A "50-50, maybe 70-30" chance'), 'A "50 50, maybe 70 30" chance')
        self.assertEqual(speakable("Won 70-30 on Friday"), "Won 70 to 30 on Friday")
        self.assertEqual(speakable("Sold in the U.K. The law and the U.S. House"), "Sold in the UK. The law and the US House")

    def test_abbreviations(self):
        self.assertEqual(speakable("Built ca. 1807 by Wm. Garrison."), "Built circa eighteen oh seven by William Garrison.")
        self.assertEqual(speakable("Brig. Gen. Lee and Maj. Gen. Hood"), "Brigadier General Lee and Major General Hood")
        self.assertEqual(speakable("Mackey Airlines, Inc. The planes"), "Mackey Airlines, Incorporated. The planes")
        self.assertEqual(speakable("1st Missouri Lt. Art., 2d Div."), "1st Missouri Light Artillery, 2nd Division.")
        self.assertEqual(speakable("Collierville, Tenn., and Miss. Jones"), "Collierville, Tennessee, and Miss. Jones")
        self.assertEqual(speakable("Huntsville, Ala. The city"), "Huntsville, Alabama. The city")
        self.assertEqual(speakable("the 1850's"), "The eighteen fifties")
        self.assertEqual(speakable("Baptist Church, Est. 1870."), "Baptist Church, Established eighteen seventy.")
        self.assertEqual(speakable("Albert Turner, Sr"), "Albert Turner Senior")
        self.assertEqual(speakable("It carries Sr-590 and CR 664."), "It carries State Road 590 and County Road 664.")


class Heteronyms(unittest.TestCase):
    def test_noun_and_verb(self):
        self.assertEqual([k for *_, k in choices("Officials suspect the driver.")], ["verb"])
        self.assertEqual([k for *_, k in choices("Police arrested a suspect.")], ["noun"])
        self.assertEqual([k for *_, k in choices("levels of lead in the water")], ["metal"])


class Phonemes(unittest.TestCase):
    def setUp(self):
        try:
            from kokoro_onnx.tokenizer import Tokenizer
        except ImportError:
            self.skipTest("kokoro-onnx not installed")
        from voice_kit.phonemes import Phonemizer
        self.ph = Phonemizer(Tokenizer().phonemize)

    def test_fixes_apply_with_endings(self):
        fix = lexicon.load()["Houthi"]
        self.assertIn(fix + "z", self.ph.phonemes("The Houthis said."))

    def test_ending_sounds(self):
        from voice_kit.phonemes import with_ending
        self.assertEqual(with_ending("hɑːmˈɑːs", "'s"), "hɑːmˈɑːsᵻz")
        self.assertEqual(with_ending("hˈɛɡsɛθ", "'s"), "hˈɛɡsɛθs")
        self.assertEqual(with_ending("hˈuːθi", "s"), "hˈuːθiz")

    def test_curly_apostrophes(self):
        self.assertIn(lexicon.load()["B'nai"], self.ph.phonemes("Temple B’nai Sholom."))

    def test_app_entries_win(self):
        from kokoro_onnx.tokenizer import Tokenizer
        from voice_kit.phonemes import Phonemizer
        ph = Phonemizer(Tokenizer().phonemize, extra={"Houthi": "hˈaʊθi"})
        self.assertIn("hˈaʊθi", ph.phonemes("A Houthi leader."))


if __name__ == "__main__":
    unittest.main()
