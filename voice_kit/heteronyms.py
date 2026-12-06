"""Pick noun or verb pronunciations for words spelled the same both ways ("a suspect" / "they suspect").

The voice's phonemizer (espeak) only reads these as verbs straight after "to" or a pronoun, so
"officials suspect fraud" or "intelligence suspects of spying" came out with the noun's stress.
This looks at the neighbouring words to decide; when the clues are unclear it leaves the word
alone and espeak's own choice stands. Standard library only, so it can be tested anywhere:

    python3 -m voice_kit.heteronyms "Officials suspect the driver fled."
"""
import re
import sys

# Words whose noun and verb forms sound different, with the forms that change too.
WORDS = {
    "suspect", "suspects", "increase", "increases", "conduct", "contract", "contracts",
    "object", "objects", "project", "projects", "protest", "protests", "record", "records",
    "present", "presents", "permit", "permits", "produce", "progress", "export", "exports",
    "transport", "transports", "convict", "convicts", "conflict", "contest", "contests",
    "desert", "deserts", "refund", "refunds", "rebel", "rebels", "survey", "surveys",
    "upgrade", "upgrades", "escort", "escorts", "compound", "compounds", "convert", "converts",
    "defect", "defects", "upset", "estimate", "estimates", "separate", "moderate", "graduate",
    "graduates", "close", "use", "uses", "abuse", "abuses", "house", "houses", "extract",
    "contrast", "attribute", "attributes", "torment",
}

# A word right before that marks a noun: "the suspect", "three suspects", "Tuesday's protest".
NOUN_BEFORE = {
    "a", "an", "the", "this", "these", "those", "his", "her", "its", "their", "our", "your", "my",
    "every", "each", "any", "some", "no", "another", "many", "several", "few", "more", "most",
    "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "dozen",
    "of", "in", "on", "for", "with", "without", "against", "by", "from", "into", "about",
    "under", "after", "before", "during", "over", "new", "former", "key", "lead", "main",
}
# A word right before that marks a verb: "they suspect", "will increase", "didn't object".
VERB_BEFORE = {
    "to", "i", "we", "you", "they", "he", "she", "it", "who", "will", "would", "can", "could",
    "may", "might", "must", "should", "shall", "do", "does", "did", "don't", "doesn't",
    "didn't", "won't", "wouldn't", "can't", "couldn't", "not", "also", "still", "never",
    "often", "now", "then", "later", "already", "jointly", "repeatedly",
}
# Adverbs in -ly that are really adjectives here ("a likely suspect", "daily use").
LY_ADJECTIVES = {"likely", "only", "early", "family", "daily", "weekly", "monthly", "yearly",
                 "elderly", "friendly", "costly", "deadly", "lonely", "holy", "ugly", "unlikely"}
# A word right after that marks a verb taking an object: "suspect the driver", "use them".
VERB_AFTER = {
    "the", "a", "an", "him", "her", "them", "us", "me", "it", "his", "their", "its", "this",
    "these", "those", "whether", "my", "our", "your",
}

# Also adjectives ("a close race", "largely separate"): only clear verb clues count for these.
ALSO_ADJECTIVES = {"close", "separate", "moderate", "upset", "present"}
STRICT_VERB_BEFORE = {"to", "will", "would", "can", "could", "may", "might", "must", "should",
                      "shall", "did", "didn't", "won't", "wouldn't", "can't", "couldn't"}
# A word right after that marks a noun even after "to": "to house arrest".
NOUN_AFTER = {"arrest", "-"}

# Words whose two readings are both nouns, so the noun/verb test can't separate them: "lead" the
# metal ("lead azide", "lead exposure") against "a 10-3 lead". Each has fixed phonemes for the less
# usual sense, which is chosen only when a neighbouring word clearly points to it; espeak's own
# reading ("leed") stands otherwise.
SENSES = {
    "lead": {
        "sense": "metal",
        "phonemes": "lˈɛd",
        # A word right after: "lead azide", "lead pipes", "lead-containing", "no lead detected".
        "after": {
            "azide", "poisoning", "poisoned", "pipe", "pipes", "piping", "paint", "paints", "exposure",
            "dust", "level", "levels", "contamination", "contaminated", "particles", "particle",
            "weights", "weight", "bullet", "bullets", "ammunition", "shot", "ore", "smelter",
            "smelters", "smelting", "acid", "service", "crystal", "glass", "apron", "aprons",
            "content", "detected", "containing", "based", "free", "lined", "laden", "tainted",
            "toxicity", "fumes", "oxide", "solder", "mine", "mines", "mining", "remediation",
            "abatement", "batteries", "battery", "styphnate", "sinker", "sinkers", "shielding",
        },
        # "Lead is toxic", "lead was harmful".
        "is": {"toxic", "poisonous", "harmful", "dangerous", "hazardous", "a"},
        # A word right before ("containing some lead", "toxic lead"), skipping "some", "no", "any".
        "before": {"containing", "contains", "contain", "contained", "toxic", "elevated", "unsafe",
                   "airborne", "detect", "detected", "melted", "molten"},
        # "levels of lead", "traces of lead", "five tons of lead".
        "of": {"levels", "level", "traces", "trace", "amounts", "amount", "concentrations",
               "concentration", "pounds", "tons", "tonnes", "ounces", "kilograms", "grams",
               "sources", "source", "exposure", "particles", "dust", "fragments", "kinds", "forms"},
    },
}
SKIP_BEFORE = {"some", "no", "any"}

# Words espeak only knows as verbs ("rih-COUNT" even in "a recount"), with the noun's phonemes.
# In the news the noun is far more common ("a recount", "10 rebounds"), so it is chosen unless
# a clue points to the verb ("will recount the ballots").
NOUN_PHONEMES = {
    "recount": "ɹˈiːkaʊnt", "recounts": "ɹˈiːkaʊnts",
    "rebound": "ɹˈiːbaʊnd", "rebounds": "ɹˈiːbaʊndz",
}

TOKEN = re.compile(r"[A-Za-z][A-Za-z'’]*|[0-9][0-9,.]*|[^\sA-Za-z0-9]")


def sense(tokens, i):
    """The less usual sense of a SENSES word at tokens[i] ("metal" for lead), or None."""
    clues = SENSES[tokens[i][2].lower()]
    words = [t[2].lower() for t in tokens]
    j = i + 1
    if j < len(words) and words[j] == "-":   # "lead-containing", "lead-based"
        j += 1
    if j < len(words) and words[j] in clues["after"]:
        return clues["sense"]
    if j + 1 < len(words) and words[j] in ("is", "was") and words[j + 1] in clues["is"] \
            and (words[j + 1] != "a" or j + 2 < len(words) and words[j + 2] in ("toxic", "neurotoxin", "heavy")):
        return clues["sense"]
    k = i - 1
    if k >= 0 and words[k] == "of":
        return clues["sense"] if k >= 1 and words[k - 1] in clues["of"] else None
    while k >= 0 and words[k] in SKIP_BEFORE:
        k -= 1
    if k >= 0 and words[k] in clues["before"]:
        return clues["sense"]
    return None


def choices(text):
    """Yield (start, end, word, kind) for each heteronym whose use is clear. kind is "noun" or
    "verb", or for a SENSES word, its less usual sense ("metal"); its phonemes are in SENSES.
    A NOUN_PHONEMES word is yielded only as a noun; its phonemes are in NOUN_PHONEMES."""
    tokens = [(m.start(), m.end(), m.group().replace("’", "'")) for m in TOKEN.finditer(text)]
    for i, (start, end, word) in enumerate(tokens):
        if word.lower() in SENSES:
            found = sense(tokens, i)
            if found:
                yield start, end, word, found
            continue
        if word.lower() in NOUN_PHONEMES:
            before = tokens[i - 1][2].lower() if i else ""
            after = tokens[i + 1][2].lower() if i + 1 < len(tokens) else ""
            if before in NOUN_BEFORE or before[:1].isdigit() or before.endswith("'s") \
                    or not (before in VERB_BEFORE or after in VERB_AFTER):
                yield start, end, word, "noun"
            continue
        if word not in WORDS:   # lowercase only: "House" is the chamber, sentence starts are rare
            continue
        before = tokens[i - 1][2].lower() if i else ""
        after = tokens[i + 1][2].lower() if i + 1 < len(tokens) else ""
        if before in NOUN_BEFORE or before[:1].isdigit() or before.endswith("'s") or after in NOUN_AFTER:
            yield start, end, word, "noun"
        elif word in ALSO_ADJECTIVES:
            if before in STRICT_VERB_BEFORE or after in VERB_AFTER:
                yield start, end, word, "verb"
        elif before in VERB_BEFORE or (before.endswith("ly") and before not in LY_ADJECTIVES):
            yield start, end, word, "verb"
        elif after in VERB_AFTER or (after == "of" and word.startswith(("suspect", "convict"))):
            yield start, end, word, "verb"


if __name__ == "__main__":
    for phrase in sys.argv[1:]:
        found = [f"{w}={pos}" for _, _, w, pos in choices(phrase)]
        print(f"{phrase}\n    {', '.join(found) or '(nothing to decide)'}")
