# voice-kit

Shared speech preparation for apps that read text aloud with the open-source
[Kokoro](https://github.com/thewh1teagle/kokoro-onnx) voice. It turns written text into what
the voice should say, and keeps one growing list of pronunciation fixes that every app benefits from.

Used by:
- **The Morning Curator** (`emjones1209/news-currerator`): the daily news podcast.
- **The history marker map** (`emjones1209/historyproject`): Drive mode reads markers aloud.

## What's here

| File | What it does | Needs |
|---|---|---|
| `voice_kit/text.py` | `speakable(text)`: years ("nineteen oh five"), money, percentages, times, units, titles ("Gov." → "Governor"), Roman numerals, and more | standard library |
| `voice_kit/heteronyms.py` | noun or verb reading for words spelled the same ("a suspect" / "they suspect"), and "lead" the metal | standard library |
| `voice_kit/pronunciations.json` | the shared fixes: word → phonemes (espeak's American IPA, as Kokoro reads it) | |
| `voice_kit/pronunciations-checked.txt` | words the check flagged that turned out fine, so they aren't flagged again | |
| `voice_kit/lexicon.py` | loading and adding to the two lists above | standard library |
| `voice_kit/phonemes.py` | `Phonemizer`: text → phonemes with the fixes and noun/verb choices applied; `steady_style()` keeps long passages at an even pace | kokoro-onnx |
| `voice_kit/check.py` | finds words the voice is likely to get wrong, by comparing espeak with the CMU Pronouncing Dictionary | phonemizer, espeakng-loader, cmudict |

The apps pin the packages they need themselves, matched to their voice: tested with
`kokoro-onnx==0.6.1`, `phonemizer==3.6.0`, `espeakng-loader==0.2.4`, `cmudict==1.1.3`.

## Using it in an app

```python
from voice_kit.text import speakable
from voice_kit.phonemes import Phonemizer, steady_style

kokoro = steady_style(Kokoro(model_path, voices_path))
ph = Phonemizer.for_kokoro(kokoro)                     # the shared fixes
ph = Phonemizer.for_kokoro(kokoro, extra="app.json")   # plus fixes for this app only
samples, rate = kokoro.create(ph.phonemes(speakable(text)), voice="af_heart", is_phonemes=True)
```

Install from GitHub (the repository is public, so no key is needed):

```
pip install https://github.com/emjones1209/voice-kit/archive/refs/heads/main.tar.gz
```

or, to add fixes, clone it and `pip install -e .` (or put the clone on `sys.path`).

`voice_kit.fingerprint()` changes whenever the code or the fixes change. Put it in a clip's
address or an episode's metadata to know which audio was made with older rules.

## Adding pronunciation fixes

From a clone, with the check's packages installed:

```
python -m voice_kit.check FILE.txt ...            # report likely mistakes in some text
python -m voice_kit.check --say "Opelika"         # how espeak says it before any fix
python -m voice_kit.check --add 'Opelika=ˌoʊpəlˈaɪkə'
python -m voice_kit.check --ok Arizona Gonzaga    # looked at, and fine as it is
python -m unittest discover tests                 # before committing
```

Then commit and push to `main`. Each app picks the change up the next time it builds.

- Write phonemes in espeak's American IPA, with `ˈ` before the main stressed vowel and `ˌ` before
  a secondary one. Use `ə` for an unstressed "uh", not `ɐ` (Kokoro says `ɐ` as "ah").
- For a common word, add the lowercase form (it covers the capitalized one too); for a name, add
  it as written. Plurals, possessives and hyphenated forms are covered automatically. Two-word
  entries ("Boca Raton") work.
- A fix here changes every app. If a word is said one way in one app and another way elsewhere
  (a place name that's also a first name), put it in that app's own list instead.
- Words the check flagged but which are fine go in `pronunciations-checked.txt` with `--ok`.

## Changing the code

A change to `text.py`, `heteronyms.py` or `phonemes.py` changes how every app speaks. Before
pushing one, compare each app's output before and after (the Curator: every issue's narration and
phonemes; the history map: every marker's text), and make sure each difference is wanted.
