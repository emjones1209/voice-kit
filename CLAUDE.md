# voice-kit

Shared speech preparation and pronunciation fixes for two apps: The Morning Curator
(`emjones1209/news-currerator`) and the history marker map (`emjones1209/historyproject`).
Read README.md first.

- Both apps build from `main` and pick up whatever is there, so keep `main` working:
  run `python -m unittest discover tests` before every push.
- Adding fixes (`python -m voice_kit.check --add` / `--ok`) is routine: commit and push to `main`
  with a message naming the words, e.g. `Pronunciations: Opelika, Heupel (Curator 2026-12-07)`.
  If the push is rejected because someone else pushed first, `git pull --rebase origin main` and
  push again; a conflict in the lists is almost always both sides adding lines, so keep both.
- Code changes (`text.py`, `heteronyms.py`, `phonemes.py`) change how both apps speak. Check both
  apps' output before and after, as README.md says, and describe the differences in the commit.
- Standard library only, except where README.md says otherwise. Don't add dependencies.
