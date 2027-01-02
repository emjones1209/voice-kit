"""Rewrite text so a speech voice reads it the way a person would: years ("nineteen ninety-one"),
money, percentages, times, units, titles ("Gov." -> "Governor"), Roman numerals and so on.

Standard library only. Shared by the apps that use voice-kit; a change here changes how all of
them speak, so check each app's output before and after (see README.md).
"""
import re

MONTHS = {"Jan.": "January", "Feb.": "February", "Aug.": "August", "Sept.": "September",
          "Oct.": "October", "Nov.": "November", "Dec.": "December"}
MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August",
               "September", "October", "November", "December"]
SCALE = r"(thousand|million|billion|trillion)"
# Words after "$10 million" that show it's an amount ("dollars"), not a noun's modifier ("dollar").
NOT_A_NOUN = "|".join("""in of to for and or a an the from over worth with on by at as into onto
    through toward towards per each apiece more less than plus this that these those last next since
    after before until when while which who whom so but if is was were are be been will would could
    should can may has have had said says online earlier already this yet too back up down off
    against between among across during under within without including using compared stolen taken
    spent paid lost owed won given he she it they we you above below short payable near
    starting ago later recently locally annually nationally overall""".split())
TITLES = {"Dr": "Doctor", "Gov": "Governor", "Sen": "Senator", "Rep": "Representative", "Lt": "Lieutenant",
          "Sgt": "Sergeant", "Capt": "Captain", "Col": "Colonel", "Adm": "Admiral", "Mt": "Mount", "Ft": "Fort",
          "Mrs": "Missus", "Mr": "Mister", "Ms": "Miz", "St": "Saint",
          "Reps": "Representatives", "Sens": "Senators", "Govs": "Governors", "Drs": "Doctors",
          "Maj": "Major", "Brig": "Brigadier", "Lieut": "Lieutenant", "Pvt": "Private", "Cpl": "Corporal",
          "Cmdr": "Commander", "Rev": "Reverend", "Hon": "Honorable", "Pres": "President",
          "Wm": "William", "Thos": "Thomas", "Geo": "George", "Chas": "Charles", "Jas": "James", "Benj": "Benjamin"}
# Abbreviations said as words wherever they appear ("Ringling Bros.", "Withers' Div."). The full stop
# stays where the abbreviation also ended the sentence.
WORDS = {"Bros": "Brothers", "Inc": "Incorporated", "Mfg": "Manufacturing", "Div": "Division"}
# Old-style state abbreviations ("Huntsville, Ala.", "28th Ill.") get spelled letter by letter.
# "Miss." counts only after a comma, so "Miss. Jones" stays as it is.
OLD_STATES = {"Ala": "Alabama", "Tenn": "Tennessee", "Ga": "Georgia", "Fla": "Florida", "Ky": "Kentucky",
              "Miss": "Mississippi", "Ark": "Arkansas", "La": "Louisiana", "Va": "Virginia", "Ind": "Indiana",
              "Ill": "Illinois"}
# Units the voice would otherwise spell out letter by letter ("mph" -> "M P H").
UNITS = [(r"(?<=\d)-mph\b", " mile-per-hour"), (r"\bmph\b", "miles per hour"), (r"\b(?:km/h|kph)\b", "kilometers per hour"), (r"\bmpg\b", "miles per gallon"),
         (r"(?<=\d) ?mm\b", " millimeter"), (r"(?<=\d) ?cm\b", " centimeters"), (r"(?<=\d) ?km\b", " kilometers"),
         (r"(?<=\d) ?kg\b", " kilograms"), (r"(?<=\d) ?lbs?\b", " pounds"), (r"(?<=\d) ?sq\.? ?ft\b", " square feet"),
         (r"(?<=\d) ?ft\b", " feet"), (r"(?<=\d) ?mi\b", " miles"), (r"(?<=\d) ?°F\b", " degrees"), (r"°", " degrees")]
ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
REGNAL_TITLES = r"Pope|King|Queen|Emperor|Empress|Prince|Princess|Tsar|Czar|Sultan|Shah"
# Words after which a Roman numeral is a plain number ("World War II" -> "World War 2"), not a name.
NUMBERED_THINGS = {"War", "Phase", "Title", "Increment", "Block", "Artemis", "Apollo", "Gemini", "Bowl", "Article",
                   "Chapter", "Part", "Volume", "Act", "Class", "Category", "Level", "Stage", "Tier", "Mark", "Type",
                   "Section", "Round", "Council", "Grade", "Division", "Bomb", "Schedule", "Vatican", "Gen", "Series", "Model"}


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def roman(numeral):
    """Value of a Roman numeral up to C (100), or None if it isn't a well-formed one."""
    values = [ROMAN_VALUES[c] for c in numeral]
    total = sum(-v if i + 1 < len(values) and v < values[i + 1] else v for i, v in enumerate(values))
    return total if 0 < total <= 100 and to_roman(total) == numeral else None


def to_roman(n):
    out = ""
    for value, letters in [(100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]:
        while n >= value:
            out, n = out + letters, n - value
    return out


def roman_numerals(t):
    """Pope Leo XIV -> Pope Leo the 14th; World War II -> World War 2 (the voice says "roman" otherwise)."""
    def regnal(m):
        n = roman(m[3])
        return f"{m[1]} {m[2]} the {ordinal(n)}" if n else m[0]
    t = re.sub(rf"\b({REGNAL_TITLES}) ([A-Z][a-z]+) ([IVXLC]+)\b", regnal, t)

    def after_word(m):
        n = roman(m[2])
        if not n:
            return m[0]
        return f"{m[1]} {n}" if m[1] in NUMBERED_THINGS else f"{m[1]} the {ordinal(n)}"
    # Two or more letters only, so the pronoun "I" is never touched; "World War I" and the like are handled separately.
    t = re.sub(r"\b([A-Z][a-z]+) ([IVXLC]{2,})\b(?!\.\w)", after_word, t)
    return re.sub(rf"\b({'|'.join(NUMBERED_THINGS)}) I\b", r"\1 1", t)


ONES = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
        "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
# A year written without a comma (1100-2099), not part of a price, decimal or longer number.
YEAR = r"(?<![\d$.,])(1[1-9]\d\d|20\d\d)(?![\d%]|[.,]\d)"


def two_digits(n):
    return ONES[n] if n < 20 else TENS[n // 10] + ("-" + ONES[n % 10] if n % 10 else "")


def say_year(y, decade=False):
    """1991 -> nineteen ninety-one, 1905 -> nineteen oh five, 1800 -> eighteen hundred, 2025 -> twenty twenty-five.
    With decade=True, the plural: 1950 -> nineteen fifties, 2000 -> two thousands."""
    hi, lo = divmod(y, 100)
    if 2000 <= y < 2010:
        return "two thousands" if decade else "two thousand" + (" " + ONES[lo] if lo else "")
    if decade:
        if lo == 0:
            return f"{two_digits(hi)} hundreds"                  # the 1900s
        last = two_digits(lo)
        return f"{two_digits(hi)} {last[:-1] + 'ies' if last.endswith('y') else last + 's'}"
    if lo == 0:
        return f"{two_digits(hi)} hundred"
    return f"{two_digits(hi)} {'oh ' + ONES[lo] if lo < 10 else two_digits(lo)}"


def speak_years(t):
    """The voice reads 1991 as "nineteen hundred ninety-one" and 1839 as "one thousand eight hundred..."."""
    t = re.sub(r"(?<=[A-Za-z])(?=(?:1[1-9]\d\d|20\d\d)\b)", " ", t)              # "M1841 Howitzer": M eighteen forty-one
    t = re.sub(YEAR + r"[-–](\d\d)\b", lambda m: f"{m[1]} to {m[1][:2]}{m[2]}", t)   # 2025-26 season
    t = re.sub(YEAR + r"[-–]" + YEAR, r"\1 to \2", t)                                  # 1839-1852
    t = re.sub(YEAR + r"['’]?s\b", lambda m: say_year(int(m[1]), decade=True), t)  # the 1950s, the 1850's
    return re.sub(YEAR, lambda m: say_year(int(m[1])), t)


# Words that can follow "a.m." in the same sentence ("7 a.m. Friday"), so its dot isn't a full stop.
TIME_FOLLOWERS = "|".join(["Central", "Eastern", "Pacific", "Mountain", "CT", "ET", "CST", "CDT", "EST", "EDT",
                           "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
                           "January", "February", "March", "April", "May", "June", "July", "August",
                           "September", "October", "November", "December", "Jan", "Feb", "Mar", "Apr",
                           "Jun", "Jul", "Aug", "Sept", "Sep", "Oct", "Nov", "Dec"])


def expand(t, abbr, word):
    """abbr. -> word, keeping the full stop where the abbreviation also ended the sentence."""
    return re.sub(rf"\b{abbr}\.(?=(\s*$|\s+[A-Z\"“]))?", lambda m: word + ("." if m[1] is not None else ""), t)


def old_states(t):
    """"Collierville, Tenn." -> "Collierville, Tennessee."; "Miss." only after a comma."""
    def state(m):
        if m[2] == "Miss" and not m[1]:
            return m[0]
        return (m[1] or "") + OLD_STATES[m[2]] + ("." if m[4] in ("", '"', "“") or m[4].isupper() else "") + m[3]
    return re.sub(rf"(,\s*)?\b({'|'.join(OLD_STATES)})\.(\s*)(?=(.?))", state, t)


def speakable(text):
    """Rewrite symbols and abbreviations the voice would otherwise read awkwardly."""
    text = text.replace("ﬁ", "fi").replace("ﬂ", "fl").replace("ﬀ", "ff")   # ligatures copied from PDFs ("Springﬁeld")
    text = re.sub(r"\bca\. (?=\d)", "circa ", text)   # "ca. 1807", before the year becomes words
    text = re.sub(r"\bEst\. (?=\d)", "Established ", text)   # "Saint Paul's Church Est. 1838"
    # Years first, while counts still carry their commas ("1,839 people" is not a year).
    text = speak_years(text)
    # The voice treats a comma inside a number as a pause ("20,000" -> "twenty, zero zero zero").
    t = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)
    # "£90 million" -> "90 million pounds" and "a €34 million deal" -> "a 34 million euro deal".
    for sign, unit in (("£", "pound"), ("€", "euro")):
        t = re.sub(rf"{sign}(\d+(?:\.\d+)?(?:\s+{SCALE})?)(?=(\s+(?!(?:{NOT_A_NOUN})\b|[a-z]{{2,}}[a-df-z]ed\b)[a-z])?)",
                   lambda m: f"{m[1]} {unit}" + ("" if m[3] and m[2] else "s"), t)
    # "1.5C (2.7F)" -> "1.5 degrees Celsius (2.7 degrees Fahrenheit)": only after a small word or a
    # bracket and before more of the sentence, so "Class 5C" and a marker's number ("1C 14") stay.
    t = re.sub(r"((?:\b(?:of|to|than|about|nearly|over|above|below|by|around|between|and|at|from|reach|roughly|under) |\()-?\d+(?:\.\d+)?)"
               r" ?([CF])\b(?=\s+[a-z(]|[).,;]|$)", lambda m: f"{m[1]} degrees {'Celsius' if m[2] == 'C' else 'Fahrenheit'}", t)
    # "$10 billion lawsuit" -> "10 billion dollar lawsuit", but "$20 billion in goods" -> "dollars".
    # Only a noun after the amount takes "dollar": not a small word ("$396 million more", "$8 million
    # each", "$189 million when"), a past participle ("$6.3 billion stolen", "$1 billion linked to";
    # "seed", "need" and "bed" are nouns) or an adverb ("$2 million locally").
    t = re.sub(rf"\$(\d[\d,.]*)\s+{SCALE}(?=\s+(?!(?:{NOT_A_NOUN})\b|[a-z]{{2,}}[a-df-z]ed\b)[a-z])",
               r"\1 \2 dollar", t)
    t = re.sub(rf"\$(\d[\d,.]*)\s+{SCALE}", r"\1 \2 dollars", t)                 # $249 million
    t = re.sub(r"\((\d+)-(\d+)(?:, (\d+)-(\d+)(?: ([A-Z][A-Za-z0-9-]+))?)?\)",     # (5-2, 3-2 SEC)
               lambda m: f", {m[1]} and {m[2]}"
               + (f", {m[3]} and {m[4]} in {'the ' + m[5] if m[5] else 'conference'}" if m[3] else "") + ",", t)
    t = re.sub(r"\$(\d[\d,]*)\.(\d\d)\b", lambda m: f"{m[1]} dollars and {int(m[2])} cents", t)  # $4.90
    # "$144,000 bid" -> "144000 dollar bid", by the same test as the millions above, and
    # only after "a", "its", "five" and the like ("about $30,000 short" is an amount).
    t = re.sub(rf"(?i:(?<=\ba )|(?<=\ban )|(?<=\bthe )|(?<=\bits )|(?<=\bhis )|(?<=\bher )|(?<=\btheir )|(?<='s )"
               rf"|(?<=\bminimum )|(?<=\bmaximum )|(?<=\bone-time )|(?<=\btwo )|(?<=\bthree )|(?<=\bfour )|(?<=\bfive ))"
               rf"\$(\d+)(?![\d.])(?=\s+(?!(?:{NOT_A_NOUN})\b|[a-z]{{2,}}[a-df-z]ed\b)[a-z])", r"\1 dollar", t)
    t = re.sub(r"\$(\d+)", r"\1 dollars", t)                                   # $17
    t = re.sub(r"(\d)\.(\d)", r"\1 point \2", t)                                   # 3.5 million (cents handled above)
    t = re.sub(r"(\d)\s?%", r"\1 percent", t)
    t = re.sub(r"\bNo\. (\d)", r"number \1", t)
    # "50-50" and "a 70-30 chance" are odds, not scores: "50 50", "70 30".
    t = re.sub(r"(?<![\d-])50-50(?![\d-])", "50 50", t)
    t = re.sub(r"(?<![\d-])(\d\d)-(\d\d)(?=[\"”]? (?:chance|odds|split)\b)",
               lambda m: f"{m[1]} {m[2]}" if int(m[1]) + int(m[2]) == 100 else m[0], t)
    t = re.sub(r"(\d)-(\d)", r"\1 to \2", t)                                        # scores, records, ranges
    t = re.sub(r"\b(\d{1,2}(?::\d\d)?) ?([ap])\.?m\.? CT\b", r"\1 \2.m. Central", t)
    # "a.m." makes the voice stop at each dot; "AM" runs the letters together. Keep the full stop
    # when "a.m." also ended the sentence ("until 6 p.m. The storm...", or the end of the text).
    t = re.sub(r"\b(\d{1,2}(?::\d\d)?) ?([ap])\.m\.(?=(\s+(?!(?:" + TIME_FOLLOWERS + r")\b)[A-Z]|\s*$))?",
               lambda m: f"{m[1]} {m[2].upper()}M" + ("." if m[3] is not None else ""), t)
    t = re.sub(r"\b(\d{1,2}(?::\d\d)?) ?([ap])m\b", lambda m: f"{m[1]} {m[2].upper()}M", t)
    # "7:30" -> "7 30", "7:05" -> "7 oh 5", "7:00" -> "7": the colon makes the voice pause.
    t = re.sub(r"\b(\d{1,2}):(\d)(\d)\b", lambda m: m[1] + ("" if m[2] + m[3] == "00" else f" oh {m[3]}" if m[2] == "0" else f" {m[2]}{m[3]}"), t)
    # The voice pauses at each dot in "U.S." or "U.N."; without dots it runs the letters together.
    # Keep the full stop before a word that can only start a new sentence ("in the U.K. The law").
    t = re.sub(r"\b((?:[A-Z]\.){2,})(?= (?:The|It|He|She|They|We|But|In|That|This|These|Those|If|When|While|Its|His|Her|Their)\b)",
               lambda m: m[1].replace(".", "") + ".", t)
    t = re.sub(r"\b((?:[A-Z]\.){2,})(?=(\s*$)?)", lambda m: m[1].replace(".", "") + ("." if m[2] is not None else ""), t)
    # Web addresses: "AL.com" -> "AL dot com"; otherwise the voice skips the dot.
    t = re.sub(r"\b([A-Za-z0-9-]+)\.(com|org|net|gov|edu|io|ai|tv|news)\b", r"\1 dot \2", t)
    t = re.sub(r"\bvs\.", "versus", t)
    t = re.sub(r"\bGen\. ", "General ", t)
    t = re.sub(r"\bLt\. Art\.", "Light Artillery", t)                         # "1st Missouri Lt. Art."
    t = re.sub(r"\b(\d*[23])d\b", lambda m: ordinal(int(m[1])), t)             # old style: "2d Division"
    t = re.sub(r"\b([A-Z][A-Za-z.'’]*) Co\.(?=(\s*$|\s+[A-Z\"“]))?", lambda m: f"{m[1]} Company" + ("." if m[2] is not None else ""), t)
    t = re.sub(r"& Co\.(?=(\s*$|\s+[A-Z\"“]))?", lambda m: "& Company" + ("." if m[1] is not None else ""), t)
    for abbr, word in WORDS.items():
        t = expand(t, abbr, word)
    t = old_states(t)
    t = re.sub(r"\b(?:SR|Sr)[- ](?=\d)", "State Road ", t)        # Florida's "SR-590"
    t = re.sub(r"\b(?:CR|Cr)[- ](?=\d)", "County Road ", t)
    t = re.sub(r",? Jr(?:\.|\b(?![-'’]))", " Junior", t)           # with or without its full stop
    t = re.sub(r",? Sr(?:\.|\b(?![-'’]))", " Senior", t)
    for abbr, word in TITLES.items():
        t = re.sub(rf"\b{abbr}\.-(?=[a-z])", word + "-", t)        # "Gov.-elect Tommy Tuberville"
        t = re.sub(rf"\b{abbr}\. (?=[A-Z])", word + " ", t)
    for pattern, words in UNITS:
        t = re.sub(pattern, words, t)
    # "SEC/ACC" and "F/A-18": the voice says "slash". "M/V" is a ship.
    t = re.sub(r"\bM/V\b", "motor vessel", t)
    t = re.sub(r"(?<=[a-z])/(?=[A-Z])", ", ", t)   # "Tennessee River/Cumberland River"
    t = re.sub(r"(?<=[A-Za-z])/(?=[A-Za-z])", " ", t)
    # "Shahed-136" -> "Shahed 136": the voice reads some of these hyphens as "minus". A run of capitals
    # ending in Xs ("F/A-XX") is letters, not a Roman numeral.
    t = re.sub(r"(?<=[A-Za-z])(?<!\bA)-(?=\d)", " ", t)   # "A 1" would be the article
    t = re.sub(r"-XX\b", "-X X", t)
    t = roman_numerals(t)
    for abbr, month in MONTHS.items():
        t = t.replace(abbr + " ", month + " ")
    # "November 3" -> "November 3rd", so the voice says "third" rather than "three".
    t = re.sub(rf"\b({'|'.join(MONTH_NAMES)}) (\d{{1,2}})\b(?!\d|st|nd|rd|th)", lambda m: f"{m[1]} {ordinal(int(m[2]))}", t)
    # "November 6th to 17" (from "Nov. 6-17") -> "November 6th to the 17th".
    t = re.sub(r"(\d(?:st|nd|rd|th)) to (\d{1,2})\b(?!\d|st|nd|rd|th| percent)", lambda m: f"{m[1]} to the {ordinal(int(m[2]))}", t)
    # "December 15th and 16:" (from "Dec. 15 and 16") -> "December 15th and the 16th:".
    t = re.sub(rf"\b((?:{'|'.join(MONTH_NAMES)}) \d{{1,2}}(?:st|nd|rd|th)) and (\d{{1,2}})(?=[:.,;]|$)",
               lambda m: f"{m[1]} and the {ordinal(int(m[2]))}", t)
    t = re.sub(r",([\"”’]?)\s*([.;:!?])", r"\1\2", t)  # a quote ending in a comma can leave 'afraid,".'
    t = t.replace("&", " and ")
    t = re.sub(r"\s+", " ", t).strip().replace(" ,", ",").replace(",,", ",")
    return t[:1].upper() + t[1:]


