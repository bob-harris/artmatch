# ArtMatch (console version)

[![tests](https://github.com/bob-harris/artmatch/actions/workflows/tests.yml/badge.svg)](https://github.com/bob-harris/artmatch/actions/workflows/tests.yml)

Affinity engine for a dating app **exclusively for artists**: people match based
on the artistic disciplines they share and their personal preferences. This
first phase is a console program written in pure Python; the web interface will
come in a later phase.

## How it works

Matching happens in three steps:

1. **Hard filters.** A profile is only considered a candidate if both directions
   pass: mutual interest in each other's gender, age ranges, the same kind of
   relationship, the same stance on open relationships, compatible views on
   children, and at least one language in common. If nobody passes, the console
   lists the highest-scoring excluded profiles and the first filter they failed.
2. **Affinity score (0-100).** Among compatible candidates, points are awarded
   for shared disciplines (60), languages (15), drinking and smoking habits (15)
   and city (10). Disciplines and languages use the Jaccard index: shared items
   over total distinct items.
3. **Likes and matches.** If A likes B and B likes A, it is a match.

## Example run

```text
$ python artmatch.py

=== ArtMatch ===
1) Log in  2) Create profile  3) List users  4) Save  0) Save and exit
> 1
Who are you? Lucia
[Lucia] 1) See suggestions  2) Send a like  3) See matches
          4) Edit profile  5) Delete account  0) Back
> 1
   70 pts  Hugo (29, Madrid) - comics, illustration, painting
   61 pts  Mateo (33, Madrid) - painting, photography, sculpture
   42 pts  Dani (32, Valencia) - film, photography, screenwriting
   19 pts  Ivan (36, Seville) - film, music, music production
```

(Actual output with the sample data in December 2026; ages change over time.)

All text is stored in **lowercase** (names, cities, disciplines, languages).
The console capitalises names and cities only for display
(`marta` → `Marta`, `cadiz` → `Cadiz`). Lookups are case- and accent-insensitive,
so `Lucia`, `lucia` and `Lucía` all refer to the same profile and logging in does
not depend on how you type a name. Accents are also ignored when comparing
languages and disciplines, so `inglés` and `ingles` count as the same language.
Existing profiles are normalised when loaded.

Profiles are **immutable** once created: every change (for example in
`4) Edit profile`) builds a new profile and validates it again, so an invalid
value can never be stored.
The gender questions also accept the plural forms `women` and `men`, as well as
`nonbinary`, and will ask again if a value is not valid.

Inside your profile you can change any field with `4) Edit profile`: name, city,
date of birth, gender, interests, dating goal, age range and the rest of the
preferences. If you rename your profile, your existing likes and matches follow
the new name. With `5) Delete account` the profile and every like sent or
received by it are removed after a confirmation; this cannot be undone.

## What this project practises

Object-oriented programming (`User`, `Platform`), sets and dictionaries,
filtering and sorting, **validation in the model** (not only in the menu), JSON
persistence with atomic writes, automated tests with `pytest` and continuous
integration with GitHub Actions.

## Project structure

| File | Contents |
| --- | --- |
| `artmatch.py` | Data model, affinity logic, persistence and console UI |
| `test_artmatch.py` | Tests for the logic, validation and persistence |
| `pyproject.toml` | Package metadata and `pytest` configuration |
| `requirements.txt` | Development dependencies (`pytest`) |
| `LICENSE` | MIT license |
| `.github/workflows/tests.yml` | CI: runs the tests on Python 3.10, 3.11 and 3.12 |

## Running it

Requires Python 3.10 or later.

```bash
python artmatch.py
```

The first run loads the sample profiles. From the menu you can create new
profiles, edit or delete your account, see suggestions, send likes and check
your matches.

On startup the program tells you whether it loaded `users.json` or started with
the sample data. Changes to `create_demo_data()` only appear when there is no
saved file: delete `users.json` to see the sample profiles again.

Changes are saved to `users.json` automatically after creating, editing or
deleting a profile and after sending a like, so closing the terminal does not
lose them. The file always lives next to `artmatch.py`, no matter which directory
you launch it from. The `4` option saves on demand and `0` saves and exits.

If `users.json` is damaged or does not have the expected format, the program
moves it aside as `users.corrupt.json`, warns you and starts with the sample data
so it never gets stuck.

## Tests

```bash
pip install -r requirements.txt
pytest -v
```

Continuous integration runs the same command on every push and every pull
request.

## Privacy

All profiles are fictional. **Only data that is used** by the filters or the
score is collected: height, marital status, drug use, political and religious
orientation are not requested. `users.json` is listed in `.gitignore`, so local data is never pushed to the
repository. The `5) Delete account` option removes a profile and all its likes,
covering the right to erasure. If the app were released with real people it
would also have to comply with the rest of the GDPR (explicit consent, etc.).

## Design decisions

- Hard filters are **symmetric**: if either profile does not fit, there is no
  candidate.
- `like` returns a `LikeResult` (`MATCH`, `LIKE`, `INCOMPATIBLE` or
  `UNKNOWN_USER`) instead of a boolean, so an error is never confused with a
  like that was recorded without a match.
- `save` first writes to a temporary file and then renames it with `os.replace`:
  an interruption mid-write never leaves the JSON truncated.
- `load` validates the whole schema (keys, types, profiles and that every like
  points to an existing user) and raises `InvalidDataError` if anything is off.
- Names are identified by a canonical key that ignores case and accents, which
  also prevents duplicate profiles such as `Martin` and `martin`.
- All text is stored in lowercase; capitalisation is applied only when printing
  names and cities. This keeps the JSON consistent and the comparisons simple.

## Next phases

- An SQL database instead of a JSON file.
- A Django server with user authentication.
- A web interface (HTML, CSS and JavaScript).
- Chat between matches, reporting and blocking profiles.
- Real distance between cities instead of comparing names.
- Bring back "do you have children?" as a mutual preference if the product needs it.

## License

Distributed under the MIT license. See the [`LICENSE`](LICENSE) file.
