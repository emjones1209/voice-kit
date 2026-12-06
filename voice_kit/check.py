"""Find words the voice is likely to mispronounce, before the audio is made.

The voice reads phonemes from espeak. This compares espeak's version of every word in some text with
the CMU Pronouncing Dictionary and reports:

  mismatch  words where espeak stresses a different syllable or uses different consonants than the
            dictionary ("con-TRAC-tor" for "CON-tractor"). Each comes with the dictionary's
            pronunciation, ready to add.
  unknown   words the dictionary doesn't have: mostly names and foreign places, which need a
            pronunciation guide to check.

Words already in pronunciations.json, heteronyms handled by heteronyms.py, and words listed in
pronunciations-checked.txt (looked at before and found fine) are left out, so the report shrinks
as the lists grow. Fixes recorded with --add and --ok go into this checkout of voice-kit; commit
and push them so every app gets them.

Needs phonemizer, espeakng-loader and cmudict (versions in README.md):

    python -m voice_kit.check FILE.txt ...           (plain text; an app can pass its own text instead)
    python -m voice_kit.check --add contractor=kˈɑːntɹæktɚ
    python -m voice_kit.check --ok Huntsville Madison
    python -m voice_kit.check --say "Bundibugyo"     (espeak alone, no fixes)
"""
import argparse
import json
import re
import sys
from pathlib import Path

from .heteronyms import WORDS as HETERONYMS
from .lexicon import add_entries, covered, load, load_checked, mark_checked

# ARPAbet (CMU dictionary) to the IPA the voice uses (espeak's American English, as in pronunciations.json).
VOWELS = {
    "AA": "ɑː", "AE": "æ", "AH": "ʌ", "AO": "ɔː", "AW": "aʊ", "AY": "aɪ", "EH": "ɛ", "ER": "ɜː",
    "EY": "eɪ", "IH": "ɪ", "IY": "iː", "OW": "oʊ", "OY": "ɔɪ", "UH": "ʊ", "UW": "uː",
}
CONSONANTS = {
    "B": "b", "CH": "tʃ", "D": "d", "DH": "ð", "F": "f", "G": "ɡ", "HH": "h", "JH": "dʒ", "K": "k",
    "L": "l", "M": "m", "N": "n", "NG": "ŋ", "P": "p", "R": "ɹ", "S": "s", "SH": "ʃ", "T": "t",
    "TH": "θ", "V": "v", "W": "w", "Y": "j", "Z": "z", "ZH": "ʒ",
}
IPA_VOWELS = set("aeiouæɑɐɒɔəɚɛɜɝɪʊʌᵻ")
DIPHTHONGS = ("aɪ", "aʊ", "eɪ", "oʊ", "ɔɪ", "əʊ")
# Consonants treated as the same when comparing: espeak's flapped t/d ("wˈɔːɾɚ"), voicing of s/z
# ("Huntsville" as "hˈʌntzvɪl"), and "ŋ" before k ("ɪŋklˈuːd"). "j", "w" and "ɹ" are left out
# entirely, since espeak and the dictionary split "-ion", "-ua" and "-ar" differently.
SAME_CONSONANT = {"ɾ": "t", "d": "t", "ʔ": "t", "ɫ": "l", "x": "k", "r": "", "ɹ": "", "z": "s",
                  "ŋ": "n", "j": "", "w": "", "ʲ": "", "̩": ""}

WORD = re.compile(r"(?<![0-9])[A-Za-zÀ-ÖØ-öø-ÿĀ-žḀ-ỿ]+(?:['’][A-Za-z]+)?")


def arpabet_to_ipa(phones):
    out = []
    for p in phones:
        base, stress = p.rstrip("012"), p[len(p.rstrip("012")):]
        if base in VOWELS:
            ipa = VOWELS[base]
            if stress == "0":
                ipa = {"AH": "ə", "ER": "ɚ", "IY": "i"}.get(base, ipa)
            out.append({"1": "ˈ", "2": "ˌ"}.get(stress, "") + ipa)
        else:
            out.append(CONSONANTS[base])
    return "".join(out)


# Spellings of the same sound in espeak and the dictionary, made equal before comparing: the
# marry/merry merger, "poor", "finger"-type "ŋɡ" and "tension"-type "ntʃ".
EQUIVALENT = [("æɹ", "ɛɹ"), ("ʊɹ", "uːɹ"), ("ŋɡ", "ŋ"), ("ntʃ", "nʃ")]


def syllables(ipa):
    """Split phonemes into vowel nuclei [(stress mark, vowel)] and a consonant skeleton."""
    for a, b in EQUIVALENT:
        ipa = re.sub(a.replace("ɹ", "([ˈˌ]?)ɹ") if "ɹ" in a else a,
                     b.replace("ɹ", r"\1ɹ") if "ɹ" in a else b, ipa)
    nuclei, consonants, mark, i = [], [], "", 0
    while i < len(ipa):
        ch = ipa[i]
        if ch in "ˈˌ":
            mark = ch
        elif ch in IPA_VOWELS:
            unit = next((d for d in DIPHTHONGS if ipa.startswith(d, i)), ch)
            nuclei.append((mark, unit))
            mark, i = "", i + len(unit)
            continue
        elif ch != "ː" and ch.strip():
            consonants.append(SAME_CONSONANT.get(ch, ch))
        i += 1
    return nuclei, re.sub(r"(.)\1", r"\1", "".join(consonants))   # "teammates": one m, not two


# Vowels heard as the same here: the cot/caught merger, "r"-coloured vowels, long and short.
VOWEL_CLASS = {"ɔ": "ɑ", "ɒ": "ɑ", "ɜ": "ɚ", "ɝ": "ɚ", "ɐ": "ə", "ᵻ": "ɪ", "ʌ": "ə", "əʊ": "oʊ"}
REDUCED = {"ə", "ɪ", "ɚ"}   # weak vowels, interchangeable in unstressed syllables


def differs(spoken, dictionary_ipa):
    """How espeak's pronunciation disagrees with a dictionary one: 'stress', 'vowel', 'sounds' or None."""
    s_nuclei, s_cons = syllables(spoken)
    d_nuclei, d_cons = syllables(dictionary_ipa)
    if s_cons != d_cons:
        return "sounds"
    if len(s_nuclei) != len(d_nuclei):
        return None   # syllables split differently ("-niə" / "-njə"); too unreliable to compare
    # Wrong stress: the syllable the dictionary stresses most gets no stress at all from espeak
    # ("kəntɹˈæktɚ" for "kˈɑːntɹˌæktɚ"). Primary-versus-secondary differences are left alone.
    d_marks = [m for m, _ in d_nuclei]
    if len(d_nuclei) > 1 and "ˈ" in d_marks and not s_nuclei[d_marks.index("ˈ")][0]:
        return "stress"
    for (s_mark, s_vowel), (d_mark, d_vowel) in zip(s_nuclei, d_nuclei):
        a = VOWEL_CLASS.get(s_vowel, s_vowel)
        b = VOWEL_CLASS.get(d_vowel, d_vowel)
        if a == b or (a in REDUCED and b in REDUCED) or {a, b} == {"i", "ɪ"}:
            continue
        # A different vowel matters in a stressed syllable, or where neither vowel is a weak one.
        if "ˈ" in (s_mark, d_mark) or (a not in REDUCED and b not in REDUCED):
            return "vowel"
    return None


def compound(word, dictionary):
    """Whether a word is two dictionary words run together ("airburst", "DroneShield")."""
    parts = re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", word)
    if len(parts) > 1:
        return all(p.lower() in dictionary for p in parts)
    if word[0].isupper():
        return False   # a name that happens to split into words ("Huawei") still needs checking
    w = word.lower().removesuffix("'s")
    return any(w[:i] in dictionary and (w[i:] in dictionary or w[i:].removesuffix("s") in dictionary)
               for i in range(3, len(w) - 2))



class Espeak:
    def __init__(self):
        import espeakng_loader
        import phonemizer
        from phonemizer.backend.espeak.wrapper import EspeakWrapper
        EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
        EspeakWrapper.set_library(espeakng_loader.get_library_path())
        self.phonemizer = phonemizer

    def __call__(self, words, lang="en-us"):
        """How espeak says each word in the middle of a sentence. Words are framed as "the WORD said"
        because alone, or at the end of a sentence, espeak reads some differently: it says "EPA" as
        a word there, but spells it out mid-sentence."""
        out = self.phonemizer.phonemize([f"the {w} said" for w in words], lang, with_stress=True, strip=True)
        return {w: " ".join(o.split(" ")[1:-1]) for w, o in zip(words, out)}




def words_in(texts):
    """Each word in some texts, with the first sentence it appears in."""
    found = {}
    for text in texts:
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            for m in WORD.finditer(sentence):
                for part in m[0].split("-"):
                    found.setdefault(part.replace("’", "'"), sentence)
    return found


def skip_words(extra=None):
    """Words not to report: those with a fix (each word of a two-word entry too) and those checked."""
    fixed = set(load(extra))
    return fixed | {w for k in fixed for w in k.split()} | load_checked()


def check(found, extra=None):
    """found: word -> example sentence (from words_in). Returns {"mismatch": [...], "unknown": [...]}."""
    import cmudict
    dictionary = cmudict.dict()
    skip = skip_words(extra)
    words = {w: s for w, s in found.items()
             if len(w) > 1 and not covered(w, skip) and w.lower() not in HETERONYMS}
    spoken = Espeak()(sorted(words))
    mismatch, unknown, seen = [], [], set()
    for word in sorted(words, key=str.lower):
        example = words[word]
        if len(example) > 160:
            i = example.find(word)
            example = "…" + example[max(0, i - 70): i + 80] + "…"
        key = word.lower().replace("’", "'")
        entries = dictionary.get(key) or (dictionary.get(key[:-2]) if key.endswith("'s") else None)
        if re.fullmatch(r"[A-Z]+(['’]s|s)?", word) and len(word) > 1:
            # Acronyms: the dictionary entry is often the wrong reading ("SEC" as "seck"). One that
            # espeak spells out letter by letter (a stress mark per letter) is almost always right.
            if sum(spoken[word].count(m) for m in "ˈˌ") >= len(re.sub(r"(['’]s|s)$", "", word)):
                continue
            entries = None
        if entries:
            options = [arpabet_to_ipa(e) for e in entries]
            if key.endswith("'s") and key not in dictionary:   # possessive of a dictionary word
                options = [o + ("ɪz" if o[-1] in "szʃʒ" or o.endswith("tʃ") or o.endswith("dʒ") else "z")
                           for o in options]
            problems = [differs(spoken[word], o) for o in options]
            if all(problems):
                kind = next(k for k in ("stress", "vowel", "sounds") if k in problems)
                mismatch.append({"word": word, "problem": kind, "voice_says": spoken[word],
                                 "dictionary": options, "example": example})
        elif word[:2].isupper() or not (compound(word, dictionary) or (key.endswith("'s") and key[:-2] in seen)):
            unknown.append({"word": word, "voice_says": spoken[word], "example": example})
        seen.add(key)
    return {"mismatch": mismatch, "unknown": unknown}


def print_report(report):
    print(f"{len(report['mismatch'])} mismatches with the dictionary:")
    for m in report["mismatch"]:
        print(f"  {m['word']} ({m['problem']}): voice says {m['voice_says']}, dictionary has "
              f"{' or '.join(m['dictionary'])}\n      \"{m['example']}\"")
    print(f"\n{len(report['unknown'])} words not in the dictionary:")
    for u in report["unknown"]:
        print(f"  {u['word']}: voice says {u['voice_says']}\n      \"{u['example']}\"")


def say(phrase):
    espeak = Espeak()
    print("American:", espeak.phonemizer.phonemize(phrase, "en-us", with_stress=True, strip=True))
    print("British: ", espeak.phonemizer.phonemize(phrase, "en-gb", with_stress=True, strip=True))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*", help="plain-text files to check")
    ap.add_argument("--add", nargs="+", metavar="WORD=PHONEMES", help="add pronunciations to pronunciations.json")
    ap.add_argument("--ok", nargs="+", metavar="WORD", help="record words as checked and fine")
    ap.add_argument("--say", help="print espeak's own reading of a phrase, before pronunciations.json applies")
    ap.add_argument("--extra", help="an app's own pronunciations JSON, laid over the shared list")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if args.add:
        add_entries(args.add)
    if args.ok:
        mark_checked(args.ok)
    if args.say:
        say(args.say)
    if not args.files:
        if not (args.add or args.ok or args.say):
            ap.print_help()
        return
    report = check(words_in(Path(f).read_text(encoding="utf-8") for f in args.files), args.extra)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_report(report)


if __name__ == "__main__":
    main()
