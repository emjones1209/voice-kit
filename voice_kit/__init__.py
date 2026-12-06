"""Shared speech preparation for apps that read text aloud with the Kokoro voice.

- voice_kit.text: rewrite text the way it should be read (years, money, titles, ...)
- voice_kit.heteronyms: noun or verb reading for words spelled the same ("a suspect" / "they suspect")
- voice_kit.lexicon: the shared pronunciation fixes (pronunciations.json) and the words checked and found fine
- voice_kit.phonemes: text to the phonemes Kokoro reads, with the fixes applied
- voice_kit.check: find words the voice is likely to say wrong, and record fixes
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent


def fingerprint():
    """A short hash of everything here that changes how text is spoken (code and pronunciations).
    Apps record it with their audio, or put it in a clip's address so changed clips are made again."""
    h = hashlib.sha256()
    for f in sorted(HERE.glob("*.py")) + [HERE / "pronunciations.json"]:
        h.update(f.name.encode())
        h.update(f.read_bytes())
    return h.hexdigest()[:12]
