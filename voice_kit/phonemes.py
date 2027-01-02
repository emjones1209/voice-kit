"""Text to the phonemes Kokoro reads, with the shared pronunciation fixes and noun/verb choices applied.

    from kokoro_onnx import Kokoro
    from voice_kit.phonemes import Phonemizer, steady_style
    kokoro = steady_style(Kokoro(model_path, voices_path))
    ph = Phonemizer.for_kokoro(kokoro)            # or Phonemizer.for_kokoro(kokoro, extra="app.json")
    samples, rate = kokoro.create(ph.phonemes(text), voice="af_heart", is_phonemes=True)

Needs kokoro-onnx (for its espeak tokenizer); nothing else here does.
"""
import re

from . import lexicon as lexicon_mod
from .heteronyms import NOUN_PHONEMES, SENSES, choices

# Kokoro picks a voice's "style" by passage length, and the style sets the pace: paragraphs longer
# than about 350 phonemes came out up to a third faster than the rest, so the speed seemed to wander
# within a story. Short passages keep their own style (it reads at the usual pace); longer ones use
# this row instead (rows 150-300 all read at a steady pace).
MAX_STYLE_ROW = 300


def steady_style(kokoro, max_row=MAX_STYLE_ROW):
    """Keep long passages at the same pace as short ones (see MAX_STYLE_ROW). Returns the voice."""
    # _style_for is private to kokoro-onnx; tested with 0.6.1.
    kokoro._style_for = lambda voice, length: voice[min(length, max_row, len(voice)) - 1]
    return kokoro


# espeak writes some unstressed "uh" sounds as ɐ ("patrol" pɐtɹˈoʊl). Kokoro was trained on ɐ only
# as the word "a" ("an", "am"); its own pipeline turns every other ɐ into ə, and left as ɐ it
# sounds like "ah" ("pah-TROHL"). Do the same here, keeping ɐ for those short words.
def kokoro_vowels(phonemes):
    return re.sub(r"\S+", lambda m: m[0] if m[0].rstrip(",.;:!?") in ("ɐ", "ɐn", "ɐm")
                  else m[0].replace("ɐ", "ə"), phonemes)


def with_ending(phonemes, ending):
    """Add a plural or possessive ending: "Hamas's" gets an extra syllable, "Hegseth's" an "s" sound."""
    if not ending:
        return phonemes
    last = phonemes[-1]
    return phonemes + ("ᵻz" if last in "szʃʒ" else "s" if last in "ptkfθ" else "z")


class Phonemizer:
    def __init__(self, espeak, extra=None):
        """espeak: a function (text, lang) -> espeak phonemes, such as Kokoro's tokenizer.phonemize.
        extra: an app's own pronunciations laid over the shared list (a JSON path or a dict)."""
        self.espeak = espeak
        lexicon = lexicon_mod.load(extra)
        # A lowercase entry also covers the word capitalized at the start of a sentence.
        lexicon.update({k[0].upper() + k[1:]: v for k, v in lexicon.items() if k.islower() and k[0].upper() + k[1:] not in lexicon})
        self.lexicon = lexicon
        # An apostrophe in an entry ("B'nai") matches a curly one in the text too.
        words = "|".join(re.escape(k).replace("'", "['’]") for k in sorted(lexicon, key=len, reverse=True))
        # Whole words only, plus plural or possessive endings ("Houthis", "Pentagon's"). A hyphen counts
        # as a word boundary ("Pentagon-wide"), as it does in the check; longer entries are tried first,
        # so a hyphenated or two-word entry ("Boca Raton") still wins over its parts.
        self.pattern = re.compile(rf"(?<!\w)({words})(['’]s|s)?(?!\w)") if lexicon else None

    @classmethod
    def for_kokoro(cls, kokoro, extra=None):
        return cls(kokoro.tokenizer.phonemize, extra)

    def phonemes(self, text, lang="en-us"):
        """Phonemize text, swapping in dictionary pronunciations and noun/verb forms where they apply."""
        phonemize = lambda t: kokoro_vowels(self.espeak(t, lang)) if t.strip() else ""
        swaps = []   # (start, end, phonemes)
        if self.pattern:
            swaps += [(m.start(), m.end(), with_ending(self.lexicon[m[1].replace("’", "'")], m[2]))
                      for m in self.pattern.finditer(text)]
        for start, end, word, kind in choices(text):
            if kind not in ("noun", "verb"):   # a sense with fixed phonemes ("lead" the metal)
                swaps.append((start, end, SENSES[word.lower()]["phonemes"]))
                continue
            if word.lower() in NOUN_PHONEMES:   # espeak has only the verb ("rih-COUNT")
                swaps.append((start, end, NOUN_PHONEMES[word.lower()]))
                continue
            # espeak says the word as a verb after "they" and as a noun after "the".
            framed = phonemize(("they " if kind == "verb" else "the ") + word).split(" ")
            if len(framed) == 2:
                swaps.append((start, end, framed[1]))
        def before_swap(t):
            # Cut off just before a swapped word, a closing "a" looks like the letter to espeak:
            # "met a" became "met AY" ahead of "Houthi leader". Say it as the article.
            p = phonemize(t)
            return re.sub(r"ˈeɪ$", "ɐ", p) if re.search(r"(?<!\S)[aA]\s*$", t) else p
        parts, pos = [], 0
        for start, end, phon in sorted(swaps):
            if start < pos:   # overlaps a dictionary word already swapped
                continue
            parts.append(before_swap(text[pos:start]))
            parts.append(phon)
            pos = end
        parts.append(phonemize(text[pos:]))
        return re.sub(r" ([,.;:!?])", r"\1", " ".join(p for p in parts if p))
