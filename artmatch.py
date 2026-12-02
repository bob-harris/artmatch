"""
ArtMatch (console version)
Affinity engine for a dating app exclusively for artists.

Core idea:
  1) HARD FILTERS: if they are not met, the pair is not even considered.
  2) SCORING: compatible pairs are ranked by affinity (0 to 100).
  3) LIKES: if A likes B and B likes A, it is a match.

Only data that is used by the filters or the score is collected.
"""
from __future__ import annotations

import json
import os
import unicodedata
from datetime import date
from enum import Enum
from pathlib import Path
from typing import Iterable, Optional

DATA_FILE = Path(__file__).resolve().with_name("users.json")

HABITS = ("never", "sometimes", "often")
WANTS_CHILDREN = ("yes", "no", "open")
LOOKING_FOR = (
    "long-term relationship",
    "something casual",
    "friendship",
    "open to see where things go",
)
GENDERS = ("woman", "man", "non-binary", "other")
MIN_AGE = 18
MAX_AGE = 99

# Score weights (they add up to 100). Change them to taste.
WEIGHT_DISCIPLINES = 60
WEIGHT_LANGUAGES = 15
WEIGHT_HABITS = 15
WEIGHT_CITY = 10


# ----------------------------------------------------------------------
# HELPERS
# ----------------------------------------------------------------------
def _text(value: str, field: str) -> str:
    """Check that the value is text and strip the surrounding spaces."""
    if not isinstance(value, str):
        raise ValueError(f"'{field}' must be text.")
    return value.strip()


def _non_empty_set(values: Iterable[str], field: str) -> set[str]:
    """Normalise a collection of strings and fail if it is invalid or empty."""
    if isinstance(values, str):
        raise ValueError(f"'{field}' must be a collection of strings, not a string.")
    try:
        items = list(values)
    except TypeError as error:
        raise ValueError(f"'{field}' must be a collection of strings.") from error
    if not all(isinstance(item, str) for item in items):
        raise ValueError(f"'{field}' only accepts strings.")
    result = {item.strip().lower() for item in items if item.strip()}
    if not result:
        raise ValueError(f"'{field}' cannot be empty.")
    return result


def _key(name: str) -> str:
    """Canonical key for names: ignores case and accents."""
    decomposed = unicodedata.normalize("NFKD", name.strip().casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


# ----------------------------------------------------------------------
# USER
# ----------------------------------------------------------------------
class User:
    """A person's profile. Every field is validated when it is created."""

    def __init__(self, name: str, birth_date: date, gender: str, city: str,
                 disciplines: Iterable[str], languages: Iterable[str],
                 looking_for: str, interested_in: Iterable[str],
                 min_age: int = MIN_AGE, max_age: int = MAX_AGE,
                 open_relationship: bool = False, drinks: str = "never",
                 smokes: str = "never", wants_children: str = "open",
                 politics: Optional[str] = None,
                 religion: Optional[str] = None) -> None:

        name = _text(name, "name").lower()
        if not name:
            raise ValueError("Name is required.")

        if not isinstance(birth_date, date):
            raise ValueError("birth_date must be a date object.")

        gender = _text(gender, "gender").lower()
        if gender not in GENDERS:
            raise ValueError(f"Invalid gender '{gender}'. Options: {GENDERS}")

        city = _text(city, "city").lower()
        if not city:
            raise ValueError("City is required.")

        disciplines = _non_empty_set(disciplines, "disciplines")
        languages = _non_empty_set(languages, "languages")

        interested_in = _non_empty_set(interested_in, "interested_in")
        unknown_genders = interested_in - set(GENDERS)
        if unknown_genders:
            raise ValueError(
                f"Unknown genders in interested_in: {sorted(unknown_genders)}. "
                f"Options: {GENDERS}"
            )

        looking_for = _text(looking_for, "looking_for").lower()
        if looking_for not in LOOKING_FOR:
            raise ValueError(
                f"Invalid looking_for '{looking_for}'. Options: {LOOKING_FOR}"
            )

        wants_children = _text(wants_children, "wants_children").lower()
        if wants_children not in WANTS_CHILDREN:
            raise ValueError(f"Invalid wants_children. Options: {WANTS_CHILDREN}")

        drinks = _text(drinks, "drinks").lower()
        smokes = _text(smokes, "smokes").lower()
        for habit in (drinks, smokes):
            if habit not in HABITS:
                raise ValueError(f"Invalid habit '{habit}'. Options: {HABITS}")

        if not isinstance(open_relationship, bool):
            raise ValueError("open_relationship must be True or False.")

        for field, value in (("politics", politics), ("religion", religion)):
            if value is not None and not isinstance(value, str):
                raise ValueError(f"'{field}' must be text or None.")
        politics = politics.strip().lower() if politics is not None else None
        religion = religion.strip().lower() if religion is not None else None

        if not isinstance(min_age, int) or not isinstance(max_age, int):
            raise ValueError("min_age and max_age must be integers.")

        if not (MIN_AGE <= min_age <= max_age <= MAX_AGE):
            raise ValueError(
                f"Invalid age range ({min_age}-{max_age}): it must satisfy "
                f"{MIN_AGE} <= min_age <= max_age <= {MAX_AGE}."
            )

        # Identity and profile
        self.name = name                       # stored lowercase
        self.birth_date = birth_date           # date object
        self.gender = gender
        self.city = city                       # stored lowercase
        self.languages = languages

        # Interests (used by the score)
        self.disciplines = disciplines

        # Preferences (used by the filters)
        self.looking_for = looking_for
        self.interested_in = interested_in
        self.min_age = min_age
        self.max_age = max_age
        self.open_relationship = open_relationship
        self.wants_children = wants_children

        # Habits
        self.drinks = drinks
        self.smokes = smokes

        # Sensitive data: optional and NOT used in the score
        self.politics = politics
        self.religion = religion

        if self.age < MIN_AGE:
            raise ValueError(
                f"{name} is not an adult: the platform is for adults only."
            )

    @property
    def key(self) -> str:
        """Canonical identifier: names are case- and accent-insensitive."""
        return _key(self.name)

    @property
    def display_name(self) -> str:
        """Capitalised name for the console; storage stays lowercase."""
        return self.name.title()

    @property
    def display_city(self) -> str:
        """Capitalised city for the console; storage stays lowercase."""
        return self.city.title()

    @property
    def age(self) -> int:
        today = date.today()
        born = self.birth_date
        before_birthday = (today.month, today.day) < (born.month, born.day)
        return today.year - born.year - before_birthday

    def to_dict(self) -> dict:
        data = self.__dict__.copy()
        data["birth_date"] = self.birth_date.isoformat()
        for field in ("disciplines", "languages", "interested_in"):
            data[field] = sorted(data[field])   # JSON does not support sets
        return data

    @classmethod
    def from_dict(cls, data: dict) -> User:
        values = dict(data)
        values["birth_date"] = date.fromisoformat(values["birth_date"])
        return cls(**values)

    def __str__(self) -> str:
        disciplines = ", ".join(sorted(self.disciplines))
        return (f"{self.display_name} ({self.age}, {self.display_city}) - "
                f"{disciplines}")


# ----------------------------------------------------------------------
# MATCHING LOGIC
# ----------------------------------------------------------------------
def compatibility_issues(a: User, b: User) -> list[str]:
    """Human-readable reasons why the pair cannot be considered."""
    issues = []
    if a.key == b.key:
        issues.append("they are the same profile")
    if b.gender not in a.interested_in:
        issues.append(
            f"{a.display_name} is not interested in people whose "
            f"gender is '{b.gender}'"
        )
    if a.gender not in b.interested_in:
        issues.append(
            f"{b.display_name} is not interested in people whose "
            f"gender is '{a.gender}'"
        )
    if not (a.min_age <= b.age <= a.max_age):
        issues.append(f"{b.display_name} is outside {a.display_name}'s age range")
    if not (b.min_age <= a.age <= b.max_age):
        issues.append(f"{a.display_name} is outside {b.display_name}'s age range")
    if a.looking_for != b.looking_for:
        issues.append(
            f"they are looking for different things "
            f"({a.looking_for} / {b.looking_for})"
        )
    if a.open_relationship != b.open_relationship:
        issues.append("they disagree about open relationships")
    if {a.wants_children, b.wants_children} == {"yes", "no"}:
        issues.append("one wants children and the other does not")
    if not (a.languages & b.languages):
        issues.append("they have no language in common")
    return issues


def is_compatible(a: User, b: User) -> bool:
    """Hard filters. All of them must pass, in both directions."""
    return not compatibility_issues(a, b)


def jaccard(set_a: set[str], set_b: set[str]) -> float:
    """Shared items / total distinct items. Returns a number between 0 and 1."""
    if not set_a and not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


def habit_similarity(x: str, y: str) -> float:
    """1 if they are equal, 0 if they are at opposite ends."""
    distance = abs(HABITS.index(x) - HABITS.index(y))
    return 1 - distance / (len(HABITS) - 1)


def affinity(a: User, b: User) -> int:
    """Score from 0 to 100 between two already compatible users."""
    habits = (habit_similarity(a.drinks, b.drinks) +
              habit_similarity(a.smokes, b.smokes)) / 2
    same_city = a.city.casefold() == b.city.casefold()
    points = (WEIGHT_DISCIPLINES * jaccard(a.disciplines, b.disciplines)
              + WEIGHT_LANGUAGES * jaccard(a.languages, b.languages)
              + WEIGHT_HABITS * habits
              + WEIGHT_CITY * same_city)
    return round(points)


# ----------------------------------------------------------------------
# PLATFORM (stores users, likes and matches)
# ----------------------------------------------------------------------
class InvalidDataError(Exception):
    """The file is missing, is not valid JSON or has an unexpected schema."""


class LikeResult(Enum):
    """Result of trying to send a like."""
    MATCH = "match"
    LIKE = "like"
    INCOMPATIBLE = "incompatible"
    UNKNOWN_USER = "unknown user"


class Platform:
    def __init__(self) -> None:
        self.users: dict[str, User] = {}          # canonical key -> User
        self.likes: set[tuple[str, str]] = set()  # (sender key, receiver key)

    def add_user(self, user: User) -> bool:
        if user.key in self.users:
            print(f"A user named {user.display_name} already exists.")
            return False
        self.users[user.key] = user
        return True

    def has_user(self, name: str) -> bool:
        return _key(name) in self.users

    def get_user(self, name: str) -> User:
        key = _key(name)
        if key not in self.users:
            raise KeyError(f"There is no user named {name!r}.")
        return self.users[key]

    def suggestions(self, name: str,
                    limit: int = 5) -> list[tuple[int, User]]:
        me = self.get_user(name)
        candidates = [(affinity(me, other), other)
                      for other in self.users.values()
                      if is_compatible(me, other)]
        candidates.sort(key=lambda pair: pair[0], reverse=True)
        return candidates[:limit]

    def like(self, sender: str, receiver: str) -> LikeResult:
        """Record the like and report what happened (match, like, error)."""
        if not self.has_user(sender) or not self.has_user(receiver):
            return LikeResult.UNKNOWN_USER
        sender_key = _key(sender)
        receiver_key = _key(receiver)
        if not is_compatible(self.users[sender_key], self.users[receiver_key]):
            return LikeResult.INCOMPATIBLE
        self.likes.add((sender_key, receiver_key))
        if (receiver_key, sender_key) in self.likes:
            return LikeResult.MATCH
        return LikeResult.LIKE

    def matches_for(self, name: str) -> list[str]:
        key = self.get_user(name).key
        return sorted(
            (self.users[receiver].name for (sender, receiver) in self.likes
             if sender == key and (receiver, sender) in self.likes),
            key=str.casefold,
        )

    def update_user(self, user_name: str, **changes) -> User:
        """Validate and apply changes to a profile, remapping likes if renamed."""
        current = self.get_user(user_name)
        data = current.to_dict()
        data.update(changes)
        if isinstance(data.get("birth_date"), date):
            data["birth_date"] = data["birth_date"].isoformat()
        updated = User.from_dict(data)

        old_key, new_key = current.key, updated.key
        if new_key != old_key and new_key in self.users:
            raise ValueError(f"A user named {updated.display_name} already exists.")
        if new_key != old_key:
            self.likes = {
                (new_key if sender == old_key else sender,
                 new_key if receiver == old_key else receiver)
                for sender, receiver in self.likes
            }
            del self.users[old_key]
        self.users[new_key] = updated
        return updated

    def delete_user(self, name: str) -> bool:
        """Remove a profile and every like sent or received by it."""
        key = _key(name)
        if key not in self.users:
            return False
        del self.users[key]
        self.likes = {(sender, receiver) for sender, receiver in self.likes
                      if sender != key and receiver != key}
        return True

    def save(self, path: Path = DATA_FILE) -> None:
        """Write to a temporary file and rename it: never leaves a half-written JSON."""
        data = {
            "users": [user.to_dict() for user in self.users.values()],
            "likes": [[self.users[sender].name, self.users[receiver].name]
                      for sender, receiver in sorted(self.likes)],
        }
        path = Path(path)
        temporary = path.with_name(path.name + ".tmp")
        content = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        temporary.write_text(content, encoding="utf-8")
        os.replace(temporary, path)

    @classmethod
    def load(cls, path: Path = DATA_FILE) -> Platform:
        """Load and validate the file. Raise InvalidDataError if anything is off."""
        path = Path(path)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as error:
            raise InvalidDataError(f"Could not read {path}: {error}") from error
        except UnicodeDecodeError as error:
            raise InvalidDataError(f"{path} is not UTF-8 encoded: {error}") from error

        try:
            data = json.loads(text)
        except json.JSONDecodeError as error:
            raise InvalidDataError(f"{path} does not contain valid JSON: {error}") from error

        if not isinstance(data, dict):
            raise InvalidDataError(f"{path} must contain a JSON object.")
        missing = {"users", "likes"} - set(data)
        if missing:
            raise InvalidDataError(f"Missing keys in {path}: {sorted(missing)}")

        users = data["users"]
        likes = data["likes"]
        if not isinstance(users, list) or not isinstance(likes, list):
            raise InvalidDataError("'users' and 'likes' must be lists.")

        platform = cls()
        for position, profile in enumerate(users):
            if not isinstance(profile, dict):
                raise InvalidDataError(
                    f"The user at position {position} is not an object."
                )
            try:
                user = User.from_dict(profile)
            except (TypeError, ValueError, KeyError) as error:
                raise InvalidDataError(
                    f"Invalid user at position {position}: {error}"
                ) from error
            if user.key in platform.users:
                raise InvalidDataError(
                    f"Duplicate name at position {position}: {user.name!r}"
                )
            platform.add_user(user)

        for position, pair in enumerate(likes):
            if (not isinstance(pair, (list, tuple)) or len(pair) != 2
                    or not all(isinstance(name, str) for name in pair)):
                raise InvalidDataError(f"Invalid like at position {position}: {pair!r}")
            sender, receiver = _key(pair[0]), _key(pair[1])
            if sender not in platform.users or receiver not in platform.users:
                raise InvalidDataError(
                    f"The like {pair!r} points to a user that does not exist."
                )
            platform.likes.add((sender, receiver))
        return platform


# ----------------------------------------------------------------------
# DEMO DATA (all fictional)
# ----------------------------------------------------------------------
def create_demo_data() -> Platform:
    platform = Platform()
    profiles = [
        User("Lucia", date(1995, 4, 12), "woman", "Madrid",
             {"painting", "illustration", "photography"}, {"spanish", "english"},
             "long-term relationship", {"man"}, 28, 40),
        User("Mateo", date(1993, 9, 3), "man", "Madrid",
             {"painting", "sculpture", "photography"},
             {"spanish", "english", "french"},
             "long-term relationship", {"woman"}, 26, 38, drinks="sometimes"),
        User("Hugo", date(1997, 1, 20), "man", "Madrid",
             {"illustration", "painting", "comics"}, {"spanish", "english"},
             "long-term relationship", {"woman"}, 22, 35),
        User("Ivan", date(1990, 6, 8), "man", "Seville",
             {"music", "music production", "film"}, {"spanish"},
             "long-term relationship", {"woman"}, 25, 40, smokes="sometimes"),
        User("Noa", date(1998, 11, 30), "non-binary", "Barcelona",
             {"dance", "theatre", "performance"},
             {"spanish", "catalan", "english"},
             "something casual", {"woman", "man", "non-binary"}, 22, 35),
        User("Sara", date(1996, 2, 14), "woman", "Barcelona",
             {"dance", "theatre", "music"}, {"spanish", "catalan"},
             "something casual", {"woman", "man", "non-binary"}, 22, 35),
        User("Dani", date(1994, 5, 25), "man", "Valencia",
             {"film", "photography", "screenwriting"}, {"spanish", "english"},
             "long-term relationship", {"woman"}, 25, 38, wants_children="no"),
        User("Elena", date(1992, 8, 17), "woman", "Valencia",
             {"film", "screenwriting", "theatre"}, {"spanish", "english"},
             "long-term relationship", {"man"}, 28, 40, wants_children="yes"),
        User("Sophia", date(1985, 3, 17), "woman", "Ceuta",
            {"film", "music"}, {"spanish", "english","italian"},
            "long-term relationship", {"man"}, 28, 49, wants_children="no")
    ]
    for profile in profiles:
        platform.add_user(profile)
    return platform


# ----------------------------------------------------------------------
# CONSOLE INPUT
# ----------------------------------------------------------------------
def ask_text(message: str, required: bool = True) -> str:
    while True:
        value = input(message).strip()
        if value or not required:
            return value
        print("This field is required.")


def ask_option(message: str, options: tuple[str, ...]) -> str:
    while True:
        value = input(f"{message} ({' / '.join(options)}): ").strip().lower()
        if value in options:
            return value
        print(f"Choose one of: {', '.join(options)}")


def ask_yes_no(message: str) -> bool:
    return ask_option(message, ("yes", "no")) == "yes"


def _normalise_gender(value: str) -> str:
    """Turn common variants (plurals, nonbinary) into a model value."""
    normalised = " ".join(value.strip().lower().replace("-", " ").split())
    aliases = {
        "women": "woman",
        "men": "man",
        "non binary": "non-binary",
        "nonbinary": "non-binary",
    }
    return aliases.get(normalised, normalised)


def ask_gender(message: str, options: tuple[str, ...] = GENDERS) -> str:
    """Ask for one gender, accepting plurals and any capitalisation."""
    while True:
        value = _normalise_gender(input(f"{message} ({' / '.join(options)}): "))
        if value in options:
            return value
        print(f"Choose one of: {', '.join(options)}")


def ask_genders(message: str,
                options: tuple[str, ...] = GENDERS) -> set[str]:
    """Ask for several genders and re-ask if any value is not valid."""
    while True:
        values = {_normalise_gender(item) for item in ask_list(message)}
        unknown = values - set(options)
        if not unknown:
            return values
        print(f"Unknown option(s): {', '.join(sorted(unknown))}. "
              f"Choose from: {', '.join(options)}")


def ask_number(message: str, minimum: int, maximum: int) -> int:
    while True:
        try:
            value = int(input(message))
        except ValueError:
            print("Enter a whole number.")
            continue
        if minimum <= value <= maximum:
            return value
        print(f"It must be between {minimum} and {maximum}.")


def ask_date(message: str) -> date:
    while True:
        try:
            return date.fromisoformat(input(f"{message} (YYYY-MM-DD): ").strip())
        except ValueError:
            print("Invalid format. Example: 1995-04-12")


def ask_list(message: str) -> list[str]:
    while True:
        items = [item.strip() for item in
                 input(f"{message} (comma-separated): ").split(",")
                 if item.strip()]
        if items:
            return items
        print("Enter at least one item.")


def save_platform(platform: Platform, path: Path = DATA_FILE) -> None:
    """Save the current state, reporting write errors without crashing."""
    try:
        platform.save(path)
    except OSError as error:
        print(f"Warning: could not save the data to {path}: {error}")


def create_user_interactive(platform: Platform,
                            path: Path = DATA_FILE) -> Optional[User]:
    """Ask for all the data in the console and add the profile to the platform."""
    print("\n--- Create profile ---")
    name = ask_text("Name (your identifier): ")
    if platform.has_user(name):
        print("A user with that name already exists.")
        return None

    birth_date = ask_date("Date of birth")
    gender = ask_gender("Gender you identify with")
    city = ask_text("City: ")
    disciplines = ask_list("Artistic disciplines you are interested in")
    languages = ask_list("Languages you speak")
    looking_for = ask_option("What are you looking for?", LOOKING_FOR)
    interested_in = ask_genders("Genders you are interested in")
    min_age = ask_number("Minimum age for your matches: ", MIN_AGE, MAX_AGE)
    max_age = ask_number("Maximum age for your matches: ", min_age, MAX_AGE)
    open_relationship = ask_yes_no("Are you looking for an open relationship?")
    wants_children = ask_option("Do you want to have children?", WANTS_CHILDREN)
    drinks = ask_option("Do you drink alcohol?", HABITS)
    smokes = ask_option("Do you smoke?", HABITS)

    print("The following fields are optional (press Enter to skip).")
    politics = ask_text("Political orientation: ", required=False) or None
    religion = ask_text("Religious orientation: ", required=False) or None

    try:
        user = User(
            name=name, birth_date=birth_date, gender=gender, city=city,
            disciplines=disciplines, languages=languages, looking_for=looking_for,
            interested_in=interested_in, min_age=min_age, max_age=max_age,
            open_relationship=open_relationship, drinks=drinks, smokes=smokes,
            wants_children=wants_children, politics=politics, religion=religion,
        )
    except ValueError as error:
        print(f"Could not create the profile: {error}")
        return None

    platform.add_user(user)
    save_platform(platform, path)
    print(f"Profile created for {user.display_name}.")
    return user


EDITABLE_FIELDS = (
    ("name", "Name"),
    ("birth_date", "Date of birth"),
    ("gender", "Gender"),
    ("city", "City"),
    ("disciplines", "Artistic disciplines"),
    ("languages", "Languages"),
    ("looking_for", "Looking for"),
    ("interested_in", "Interested in"),
    ("age_range", "Age range"),
    ("open_relationship", "Open relationship"),
    ("wants_children", "Wants children"),
    ("drinks", "Drinks"),
    ("smokes", "Smokes"),
    ("politics", "Politics"),
    ("religion", "Religion"),
)


def _format_profile_field(user: User, field: str) -> str:
    """Current value of a profile field, ready to print in the menu."""
    if field == "age_range":
        return f"{user.min_age}-{user.max_age}"
    if field == "name":
        return user.display_name
    if field == "city":
        return user.display_city
    value = getattr(user, field)
    if field == "birth_date":
        return f"{value.isoformat()} (age {user.age})"
    if isinstance(value, set):
        return ", ".join(sorted(value))
    if isinstance(value, bool):
        return "yes" if value else "no"
    if value is None or value == "":
        return "(not set)"
    return str(value)


def _ask_new_profile_value(field: str):
    """Ask for a new value using the same prompts as profile creation."""
    prompts = {
        "name": lambda: ask_text("New name: "),
        "birth_date": lambda: ask_date("New date of birth"),
        "gender": lambda: ask_gender("New gender"),
        "city": lambda: ask_text("New city: "),
        "disciplines": lambda: ask_list("New artistic disciplines"),
        "languages": lambda: ask_list("New languages"),
        "looking_for": lambda: ask_option("New dating goal", LOOKING_FOR),
        "interested_in": lambda: ask_genders("New genders you are interested in"),
        "open_relationship": lambda: ask_yes_no(
            "Are you looking for an open relationship?"
        ),
        "wants_children": lambda: ask_option(
            "Do you want to have children?", WANTS_CHILDREN
        ),
        "drinks": lambda: ask_option("Do you drink alcohol?", HABITS),
        "smokes": lambda: ask_option("Do you smoke?", HABITS),
        "politics": lambda: ask_text(
            "New political orientation: ", required=False
        ) or None,
        "religion": lambda: ask_text(
            "New religious orientation: ", required=False
        ) or None,
    }
    return prompts[field]()


def edit_profile_interactive(platform: Platform, name: str,
                             path: Path = DATA_FILE) -> str:
    """Let the user change any field. Returns the (possibly new) display name."""
    while True:
        user = platform.get_user(name)
        print("\n--- Edit profile ---")
        for index, (field, label) in enumerate(EDITABLE_FIELDS, start=1):
            print(f"{index:>2}) {label}: {_format_profile_field(user, field)}")
        print(" 0) Back")

        option = input("> ").strip()
        if option == "0":
            return user.display_name
        if not option.isdigit() or not 1 <= int(option) <= len(EDITABLE_FIELDS):
            print("Invalid option.")
            continue

        field, label = EDITABLE_FIELDS[int(option) - 1]
        if field == "age_range":
            min_age = ask_number("New minimum age: ", MIN_AGE, MAX_AGE)
            max_age = ask_number("New maximum age: ", min_age, MAX_AGE)
            changes = {"min_age": min_age, "max_age": max_age}
        else:
            changes = {field: _ask_new_profile_value(field)}

        try:
            updated = platform.update_user(name, **changes)
        except ValueError as error:
            print(f"Could not update the profile: {error}")
            continue

        save_platform(platform, path)
        name = updated.display_name
        print(f"Updated {label.lower()}: "
              f"{_format_profile_field(updated, field)}")


# ----------------------------------------------------------------------
# CONSOLE MENUS
# ----------------------------------------------------------------------
def user_menu(platform: Platform, name: str,
              path: Path = DATA_FILE) -> None:
    while True:
        print(f"\n[{name}] 1) See suggestions  2) Send a like  "
              "3) See matches")
        print("          4) Edit profile  5) Delete account  0) Back")
        option = input("> ").strip()

        if option == "1":
            me = platform.get_user(name)
            suggestions = platform.suggestions(name)
            if not suggestions:
                print("No compatible candidates right now.")
                excluded = []
                for other in platform.users.values():
                    if other.key == me.key:
                        continue
                    issues = compatibility_issues(me, other)
                    if issues:
                        excluded.append(
                            (affinity(me, other), other.display_name, issues[0])
                        )
                excluded.sort(key=lambda item: item[0], reverse=True)
                for points, other_name, reason in excluded[:3]:
                    print(f"  {points:>3} pts  {other_name} - excluded: {reason}")
            for points, other in suggestions:
                print(f"  {points:>3} pts  {other}")
        elif option == "2":
            target = input("Who do you like? ").strip()
            result = platform.like(name, target)
            if result is LikeResult.MATCH:
                print(f"It's a match with {platform.get_user(target).display_name}!")
            elif result is LikeResult.LIKE:
                print("Like sent.")
            elif result is LikeResult.INCOMPATIBLE:
                reason = compatibility_issues(platform.get_user(name),
                                              platform.get_user(target))[0]
                print(f"These profiles are not compatible: {reason}.")
            else:
                print("That user does not exist.")
            if result in (LikeResult.MATCH, LikeResult.LIKE):
                save_platform(platform, path)
        elif option == "3":
            matches = platform.matches_for(name)
            names = ", ".join(platform.get_user(match).display_name
                              for match in matches)
            print("Your matches:", names if matches else "none yet")
        elif option == "4":
            name = edit_profile_interactive(platform, name, path)
        elif option == "5":
            if ask_yes_no("Delete your account and all your likes?"):
                platform.delete_user(name)
                save_platform(platform, path)
                print("Your account has been deleted.")
                break
            print("Account not deleted.")
        elif option == "0":
            break
        elif platform.has_user(option):
            print("That is a user name. Choose 2) Send a like first.")
        else:
            print("Invalid option.")


def main_menu(platform: Platform, path: Path = DATA_FILE) -> None:
    while True:
        print("\n=== ArtMatch ===")
        print("1) Log in  2) Create profile  3) List users  4) Save  "
              "0) Save and exit")
        option = input("> ").strip()

        if option == "1":
            name = input("Who are you? ").strip()
            if platform.has_user(name):
                user_menu(platform, platform.get_user(name).display_name, path)
            else:
                print("That user does not exist.")
        elif option == "2":
            create_user_interactive(platform, path)
        elif option == "3":
            for user in platform.users.values():
                print(" ", user)
        elif option == "4":
            save_platform(platform, path)
            print(f"Saved to {path}")
        elif option == "0":
            save_platform(platform, path)
            print(f"Saved to {path}. See you soon!")
            break
        elif platform.has_user(option):
            print("That is a user name. Choose 1) Log in first.")
        else:
            print("Invalid option.")


def start_platform(path: Path = DATA_FILE) -> Platform:
    """Load saved data, or start with the demo if it is missing or damaged."""
    path = Path(path)
    if not path.exists():
        demo = create_demo_data()
        print(f"Starting with {len(demo.users)} sample profiles.")
        return demo
    try:
        platform = Platform.load(path)
        print(f"Loaded {len(platform.users)} profiles from {path}.")
        return platform
    except InvalidDataError as error:
        backup = path.with_name(f"{path.stem}.corrupt{path.suffix}")
        try:
            os.replace(path, backup)
            detail = f"A copy has been saved to {backup}."
        except OSError:
            detail = "The damaged file could not be moved aside."
        print(f"\nWarning: {error}\n{detail} Starting with the sample data.")
        return create_demo_data()


def main() -> None:
    platform = start_platform()
    try:
        main_menu(platform)
    except (KeyboardInterrupt, EOFError):
        save_platform(platform)
        print(f"\nSaved to {DATA_FILE}. See you soon!")


if __name__ == "__main__":
    main()
