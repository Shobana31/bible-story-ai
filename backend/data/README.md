# Bible text files

| File | Translation | Source | Licence |
|---|---|---|---|
| `bibles/kjv.txt` | King James Version (Pure Cambridge Edition) | openbible.com/textfiles/kjv.txt | Public domain |
| `bibles/bsb.txt` | Berean Standard Bible | bereanbible.com/bsb.txt | Public domain (dedicated) |
| `private/nkjv.tsv` | New King James Version | You supply it (never committed) | © Thomas Nelson |

Load them into PostgreSQL with:

```bash
cd backend && .venv/bin/python manage.py load_bible          # KJV, BSB, and NKJV if the file exists
.venv/bin/python manage.py load_bible NKJV                   # just one translation
.venv/bin/python manage.py load_bible NKJV --file path.tsv   # from another file
```

Re-running replaces that translation's verses in one transaction. Every line is
checked against the versification first, so a bad file changes nothing.

## Format

UTF-8, one verse per line: the reference, a tab, then the text. Lines that
don't match (titles, headers) are skipped.

```
Daniel 6:10<TAB>Now when Daniel learned that the document had been signed, ...
```

- KJV and BSB must contain all 31,102 verses.
- The KJV's `[bracketed]` translator words are shown without brackets.
- BSB leaves 16 disputed verses empty (for example Matthew 17:21); they are
  stored empty and skipped when a passage is shown.

## NKJV (curated passages only)

NKJV text is copyrighted. Thomas Nelson allows up to 500 verses without
written permission, as long as the notice is shown. So the NKJV file holds
only the story passages the app uses, and the loader refuses more than
`NKJV_MAX_VERSES` (500).

1. Create `backend/data/private/nkjv.tsv` (the folder is git-ignored) in the
   format above, with the passages you want, e.g. all of Daniel 6 (28 verses).
2. Run `manage.py load_bible NKJV`.

When a passage isn't fully loaded in NKJV, the app uses BSB for the whole
passage and says so (`fell_back: true` plus a `note`). The automated tests use
a clearly fake NKJV stand-in instead of real text (`tests/bible_data.py`).
