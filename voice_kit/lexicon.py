"""The shared pronunciation list (pronunciations.json) and the words checked and found fine
(pronunciations-checked.txt). Standard library only.

An app can lay its own short list over the shared one, for words that are said differently in that
app only: load(extra="path/to/app-pronunciations.json"). Entries there win.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEXICON_FILE = HERE / "pronunciations.json"
CHECKED_FILE = HERE / "pronunciations-checked.txt"


def read(path):
    return {k: v for k, v in json.loads(Path(path).read_text(encoding="utf-8")).items() if not k.startswith("_")}


def load(extra=None):
    """Word -> phonemes, the shared list with an app's own entries (a path or a dict) laid over it."""
    lexicon = read(LEXICON_FILE)
    if extra:
        lexicon.update(extra if isinstance(extra, dict) else read(extra))
    return lexicon


def load_checked():
    if not CHECKED_FILE.exists():
        return set()
    return {w.strip() for w in CHECKED_FILE.read_text(encoding="utf-8").splitlines()
            if w.strip() and not w.startswith("#")}


def covered(word, names):
    """Whether a word, or its plural or possessive, is in a set (lowercase entries match any case)."""
    forms = {word}
    for ending in ("'s", "’s", "s"):
        if word.endswith(ending) and len(word) > len(ending) + 1:
            forms.add(word[: -len(ending)])
    return any(f in names or f.lower() in names for f in forms)


def add_entries(pairs, path=LEXICON_FILE):
    """Add WORD=PHONEMES entries to a pronunciation file, keeping its layout (one entry per line).
    Returns how many were added."""
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    current = json.loads(text)
    lines = text.rstrip().splitlines()
    assert lines[-1] == "}", f"{path.name} should end with a closing brace on its own line"
    added = 0
    for pair in pairs:
        word, _, ipa = pair.partition("=")
        word, ipa = word.strip(), ipa.strip()
        if not word or not ipa:
            sys.exit(f"Use WORD=PHONEMES, not {pair!r}")
        if word in current:
            print(f"{word} is already in {path.name} as {current[word]}; edit it by hand to change it.")
            continue
        if not lines[-2].rstrip().endswith(","):
            lines[-2] = lines[-2].rstrip() + ","
        lines.insert(-1, f"  {json.dumps(word, ensure_ascii=False)}: {json.dumps(ipa, ensure_ascii=False)}")
        current[word] = ipa
        added += 1
        print(f"Added {word}: {ipa}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    json.loads(path.read_text(encoding="utf-8"))  # still valid JSON
    return added


def mark_checked(words):
    checked = load_checked() | {w.strip() for w in words if w.strip()}
    header = ("# Words the pronunciation check flagged that turned out to be said correctly.\n"
              "# voice_kit.check skips them. One word per line.\n")
    CHECKED_FILE.write_text(header + "\n".join(sorted(checked, key=str.lower)) + "\n", encoding="utf-8")
    print(f"Marked as checked: {', '.join(words)}")
