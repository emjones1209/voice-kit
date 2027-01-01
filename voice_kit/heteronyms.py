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
    "first", "second", "third", "fourth", "fifth",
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

# People who can "suspect" something: "officials suspect Russian sabotage".
SUSPECTERS = {"officials", "agencies", "researchers", "police", "investigators", "authorities", "scientists",
              "experts", "archaeologists", "detectives", "prosecutors", "doctors", "deputies"}
# Things that "close" at the end of a day or for good: "polls close at 8".
CLOSERS = {"polls", "schools", "stores", "shops", "offices", "banks", "markets", "roads", "lanes", "doors", "sites",
           "restaurants", "voting", "applications", "nominations", "registration"}
# A word after "present" that it's the verb for: "courts present some countries as safe".
PRESENTED = VERB_AFTER | {"some", "several", "many", "new", "evidence", "findings", "awards", "serious", "two", "three"}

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
    # "Live" as in "people live here", where espeak says the "live music" one.
    "live": {
        "sense": "dwell",
        "phonemes": "lˈɪv",
        "after": {"along", "alone", "longer", "more", "independently"},
        "is": set(),
        "before": {"people", "residents", "women", "men", "families", "children", "americans", "africans",
                   "alabamians", "palestinians", "ukrainians", "israelis", "christians", "muslims", "users",
                   "seniors", "veterans", "refugees", "billionaires", "humans"},
        "of": set(),
    },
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
                   "airborne", "detect", "detected", "detectable", "melted", "molten"},
        # "levels of lead", "traces of lead", "five tons of lead".
        "of": {"levels", "level", "traces", "trace", "amounts", "amount", "concentrations",
               "concentration", "pounds", "tons", "tonnes", "ounces", "kilograms", "grams",
               "sources", "source", "exposure", "particles", "dust", "fragments", "kinds", "forms"},
    },
}
SKIP_BEFORE = {"some", "no", "any"}

# "Defense" and "offense" are DEE-fense and AW-fense on a field, dih-FENSE and uh-FENSE everywhere
# else (the military, the courts, crimes). The neighbouring words rarely settle it ("the defense
# allowed 87"), so the whole passage does: the sports sense is chosen when it talks about a game.
SENSES.update({w: {"sense": "sports", "phonemes": ipa} for w, ipa in {
    "defense": "dˈiːfɛns", "defenses": "dˈiːfɛnsᵻz",
    "offense": "ˈɔːfɛns", "offenses": "ˈɔːfɛnsᵻz",
    "defense's": "dˈiːfɛnsᵻz", "offense's": "ˈɔːfɛnsᵻz"}.items()})
SPORTS_WORDS = re.compile(r"""\b(?:football|basketball|soccer|volleyball|hockey|quarterbacks?|quarterbacked
    |touchdowns?|linebackers?|cornerbacks?|receivers?|lineman|linemen|halftime|heisman|ncaa|fbs|fcs|nfl|nba
    |playoffs?|coach|coached|coaches|crimson\ tide|tide's|rebounds|three-pointers?|fumbled?|punts?
    |(?:offensive|defensive)\ coordinators?|field\ goals?|end\ zone|run\ game|running\ game|transfer\ portal
    |beat\b.{0,60}\b\d+\ to\ \d+)\b""", re.I | re.X)
# Enough for "offense" alone, which off the field is nearly always a crime and worded as one.
OFFENSE_WORDS = re.compile(r"\b(?:team|teams|season|players|game|games|yards)\b", re.I)
# Right before or after, these settle it by themselves.
SPORTS_BEFORE = {"run", "pass", "passing", "rushing", "scoring", "zone", "perimeter"}
NOT_SPORTS_BEFORE = {"air", "missile", "national", "civil", "legal", "criminal", "drone", "self", "title",
                     "insanity", "sexual", "capital", "federal", "felony", "misdemeanor", "first-time",
                     "serious", "violent", "sex", "drug", "traffic", "impeachable", "chargeable"}
NOT_SPORTS_AFTER = {"attorney", "attorneys", "lawyer", "lawyers", "counsel", "team", "industry", "contractor",
                    "contractors", "contract", "contracts", "company", "companies", "budget", "spending",
                    "ministry", "minister", "secretary", "department", "official", "officials", "policy",
                    "bill", "systems", "system", "technology", "of"}

# "Bow" rhymes with "cow" for a ship's front and for bending ("took a bow", "bow out"), and with "go"
# for an archer's, a violin's or a ribbon's, which is espeak's reading. The passage decides for a ship.
SENSES.update({w: {"sense": "ship", "phonemes": ipa} for w, ipa in {"bow": "bˈaʊ", "bows": "bˈaʊz"}.items()})
SHIP_WORDS = re.compile(r"\b(?:ships?|warships?|vessels?|boats?|corvettes?|frigates?|destroyers?|submarines?|tankers?"
                        r"|freighters?|ferry|ferries|yachts?|barges?|hull|stern|capsized|sank|aboard)\b", re.I)
NOT_SHIP_BOW = re.compile(r"\b(?:arrows?|arrowheads?|archers?|archery|bow ?strings?|violins?|cellos?|fiddles?|ribbons?"
                          r"|bow (?:ties?|hunt\w*|season))\b", re.I)


def bow_sense(tokens, i, text):
    """"ship" when "bow" at tokens[i] rhymes with "cow", or None."""
    if not tokens[i][2].islower() or NOT_SHIP_BOW.search(text):
        return None
    before = tokens[i - 1][2].lower() if i else ""
    after = tokens[i + 1][2].lower() if i + 1 < len(tokens) else ""
    bending = after in ("out", "to", "down") and before in VERB_BEFORE \
        or before == "a" and i > 1 and tokens[i - 2][2].lower() in ("take", "takes", "took", "taking")
    return "ship" if bending or SHIP_WORDS.search(text) else None


# Words espeak only knows as verbs ("rih-COUNT" even in "a recount"), with the noun's phonemes.
# In the news the noun is far more common ("a recount", "10 rebounds"), so it is chosen unless
# a clue points to the verb ("will recount the ballots").
NOUN_PHONEMES = {
    "recount": "ɹˈiːkaʊnt", "recounts": "ɹˈiːkaʊnts",
    "rebound": "ɹˈiːbaʊnd", "rebounds": "ɹˈiːbaʊndz",
    "import": "ˈɪmpɔːɹt", "imports": "ˈɪmpɔːɹts", "refund": "ɹˈiːfʌnd", "refunds": "ɹˈiːfʌndz",
    "advocate": "ˈædvəkət", "advocates": "ˈædvəkəts", "delegate": "dˈɛlɪɡət", "delegates": "dˈɛlɪɡəts",
    "affiliate": "əfˈɪliət", "affiliates": "əfˈɪliəts", "associate": "əsˈoʊsiət", "associates": "əsˈoʊsiəts",
}

TOKEN = re.compile(r"[A-Za-z][A-Za-z'’]*|[0-9][0-9,.]*|[^\sA-Za-z0-9]")


def sports_sense(tokens, i, text):
    """"sports" when "defense" or "offense" at tokens[i] is a team's, or None."""
    word = tokens[i][2]
    if not word.islower():   # "the Defense Department", "Breaking Defense"
        return None
    before = tokens[i - 1][2].lower() if i else ""
    if before == "-" and i > 1:   # "self-defense", "zone-defense"
        before = tokens[i - 2][2].lower()
    after = tokens[i + 1][2].lower() if i + 1 < len(tokens) else ""
    if before in NOT_SPORTS_BEFORE or after in NOT_SPORTS_AFTER:
        return None
    text = text.replace("’", "'")
    if before in SPORTS_BEFORE or SPORTS_WORDS.search(text) \
            or word == "offense" and OFFENSE_WORDS.search(text):
        return "sports"
    return None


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
            by_passage = {"sports": sports_sense, "ship": bow_sense}.get(SENSES[word.lower()]["sense"])
            found = by_passage(tokens, i, text) if by_passage else sense(tokens, i)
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
        # "The close of trading", "polls close at 8" and "close at 7" all end in a z.
        if word == "close" and (before in CLOSERS or before == "the" and after in ("of", "after", ".", ",")
                                or after == "at" and i + 2 < len(tokens) and tokens[i + 2][2][:1].isdigit()
                                or after == "or" and i + 2 < len(tokens) and tokens[i + 2][2] in ("suspend", "sell", "cut")):
            yield start, end, word, "verb"
            continue
        if word == "suspect" and before in SUSPECTERS:
            yield start, end, word, "verb"
            continue
        # "Courts present some countries as safe", but not "residents present at the meeting".
        if word == "present" and before.endswith("s") and before not in NOUN_BEFORE and "'" not in before \
                and after in PRESENTED:
            yield start, end, word, "verb"
            continue
        # "Access to records", "led to contracts": "to" before a plural is never the start of a verb.
        if before == "to" and word.endswith("s"):
            yield start, end, word, "noun"
            continue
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
