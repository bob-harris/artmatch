"""ArtMatch tests. Run with:  pytest -v"""
import json
from dataclasses import FrozenInstanceError, replace
from datetime import date

import pytest

from artmatch import (DATA_FILE, GENDERS, InvalidDataError, LikeResult,
                      LOOKING_FOR, Platform, User, affinity, ask_gender,
                      ask_genders, compatibility_issues, create_demo_data,
                      create_user_interactive, habit_similarity, is_compatible,
                      jaccard, main_menu, start_platform, user_menu)


def make_user(name="A", **changes):
    """Create a base user and override only what each test needs."""
    data = dict(
        name=name, birth_date=date(1995, 1, 1), gender="woman",
        city="Madrid", disciplines={"painting"}, languages={"spanish"},
        looking_for="long-term relationship", interested_in={"man"},
        min_age=18, max_age=99,
    )
    data.update(changes)
    return User(**data)


def compatible_pair():
    a = make_user("A", gender="woman", interested_in={"man"})
    b = make_user("B", gender="man", interested_in={"woman"})
    return a, b


def platform_with_pair():
    platform = Platform()
    a, b = compatible_pair()
    platform.add_user(a)
    platform.add_user(b)
    return platform


# --- jaccard and habits ------------------------------------------------
def test_jaccard_identical_sets():
    assert jaccard({"a", "b"}, {"a", "b"}) == 1.0


def test_jaccard_nothing_in_common():
    assert jaccard({"a"}, {"b"}) == 0.0


def test_jaccard_partial_overlap():
    assert jaccard({"a", "b"}, {"b", "c"}) == pytest.approx(1 / 3)


def test_jaccard_empty_sets():
    assert jaccard(set(), set()) == 0.0


def test_habit_similarity():
    assert habit_similarity("never", "never") == 1
    assert habit_similarity("never", "often") == 0
    assert habit_similarity("never", "sometimes") == 0.5


# --- model validation --------------------------------------------------
@pytest.mark.parametrize("changes", [
    {"looking_for": "whatever"},
    {"gender": "cat"},
    {"wants_children": "maybe"},
    {"drinks": "always"},
    {"smokes": "always"},
    {"open_relationship": "yes"},
    {"open_relationship": 1},
    {"name": "   "},
    {"city": "   "},
    {"disciplines": set()},
    {"languages": set()},
    {"interested_in": set()},
    {"interested_in": {"martian"}},
    {"min_age": 17},
    {"max_age": 100},
    {"min_age": 40, "max_age": 30},
    {"name": 5},
    {"gender": 5},
    {"city": 5},
    {"looking_for": 5},
    {"wants_children": 5},
    {"drinks": 5},
    {"smokes": 5},
    {"min_age": "18"},
    {"max_age": 99.5},
    {"disciplines": "painting"},
    {"languages": "spanish"},
    {"interested_in": "man"},
])
def test_model_rejects_invalid_data(changes):
    with pytest.raises(ValueError):
        make_user(**changes)


def test_model_rejects_minors():
    with pytest.raises(ValueError, match="adult"):
        make_user(birth_date=date(date.today().year - 17, 1, 1))


def test_model_rejects_future_birth_dates():
    with pytest.raises(ValueError, match="adult"):
        make_user(birth_date=date(date.today().year + 1, 1, 1))


def test_birth_date_must_be_a_date():
    with pytest.raises(ValueError, match="date object"):
        make_user(birth_date="1995-01-01")


def test_model_normalises_text():
    user = make_user(gender="WOMAN", looking_for="LONG-TERM RELATIONSHIP",
                     wants_children="OPEN", drinks="NEVER")
    assert user.gender == "woman"
    assert user.looking_for == "long-term relationship"
    assert user.wants_children == "open"
    assert user.drinks == "never"


def test_city_is_capitalised_in_the_console():
    user = make_user(city="Buenos Aires")
    assert user.city == "buenos aires"
    assert "Buenos Aires" in str(user)


def test_names_and_cities_are_stored_in_lowercase():
    user = make_user(name="PAKO", city="EDINBURGH")
    assert user.name == "pako"
    assert user.city == "edinburgh"


def test_names_and_cities_are_capitalised_only_for_display():
    user = make_user(name="marta", city="cadiz")
    assert user.name == "marta"
    assert user.city == "cadiz"
    assert user.display_name == "Marta"
    assert user.display_city == "Cadiz"
    assert str(user).startswith("Marta (")
    assert ", Cadiz)" in str(user)


def test_loaded_profiles_are_normalised():
    raw = make_user().to_dict()
    raw["name"] = "MARTA"
    raw["city"] = "CADIZ"
    loaded = User.from_dict(raw)
    assert loaded.name == "marta"
    assert loaded.city == "cadiz"
    assert loaded.display_name == "Marta"
    assert loaded.display_city == "Cadiz"


# --- console input ------------------------------------------------------
def test_gender_identity_accepts_plurals_and_case(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "Women")
    assert ask_gender("Gender") == "woman"


def test_interested_in_accepts_plurals_and_case(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "Women, MEn, NONBINARY")
    assert ask_genders("Genders") == {"woman", "man", "non-binary"}


def test_interested_in_reasks_after_an_invalid_value(monkeypatch, capsys):
    answers = iter(["cats", "non-binary"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    assert ask_genders("Genders") == {"non-binary"}
    assert "Unknown option" in capsys.readouterr().out


# --- user --------------------------------------------------------------
def test_invalid_habit_raises():
    with pytest.raises(ValueError):
        make_user(drinks="always")


def test_dictionary_round_trip():
    original = make_user("A", disciplines={"painting", "dance"})
    copy = User.from_dict(original.to_dict())
    assert copy.to_dict() == original.to_dict()


def test_dictionary_does_not_store_unused_data():
    keys = set(make_user().to_dict())
    assert keys == {
        "name", "birth_date", "gender", "city", "languages", "disciplines",
        "looking_for", "interested_in", "min_age", "max_age",
        "open_relationship", "wants_children", "drinks", "smokes",
    }


def test_old_files_with_removed_fields_still_load():
    raw = make_user().to_dict()
    raw["politics"] = "green"
    raw["religion"] = "spiritual"
    loaded = User.from_dict(raw)
    assert "politics" not in loaded.to_dict()
    assert loaded.name == "a"


def test_user_is_immutable():
    user = make_user()
    with pytest.raises(FrozenInstanceError):
        user.looking_for = "friendship"
    assert user.looking_for == "long-term relationship"


def test_replace_validates_the_new_values():
    user = make_user()
    with pytest.raises(ValueError):
        replace(user, looking_for="whatever")
    with pytest.raises(ValueError):
        replace(user, min_age=40, max_age=30)


# --- case-insensitive names --------------------------------------------
def test_user_lookup_ignores_case():
    platform = Platform()
    platform.add_user(make_user("Martin"))
    assert platform.has_user("martin")
    assert platform.has_user("MARTIN")
    assert platform.get_user("mArTiN").name == "martin"
    assert platform.get_user("mArTiN").display_name == "Martin"


def test_user_lookup_ignores_accents():
    platform = Platform()
    platform.add_user(make_user("Lucia"))
    assert platform.get_user("Lucía").name == "lucia"
    assert platform.get_user("Lucía").display_name == "Lucia"


def test_duplicate_names_are_rejected_regardless_of_case():
    platform = Platform()
    platform.add_user(make_user("Martin"))
    assert platform.add_user(make_user("martin")) is False


def test_likes_and_matches_ignore_name_case():
    platform = platform_with_pair()
    assert platform.like("a", "b") is LikeResult.LIKE
    assert platform.like("B", "A") is LikeResult.MATCH
    assert platform.matches_for("a") == ["b"]


def test_unknown_user_lookup_raises():
    with pytest.raises(KeyError):
        Platform().get_user("Nobody")


def test_compatibility_issues_reports_the_reason():
    a = make_user("Pako", gender="man", interested_in={"woman"})
    b = make_user("Sophia", gender="other", interested_in={"man"})
    issues = compatibility_issues(a, b)
    assert any("not interested in people whose gender is 'other'" in issue
               for issue in issues)
    assert not is_compatible(a, b)


# --- hard filters ------------------------------------------------------
def test_base_pair_is_compatible():
    a, b = compatible_pair()
    assert is_compatible(a, b) and is_compatible(b, a)


def test_user_is_not_compatible_with_itself():
    a, _ = compatible_pair()
    assert not is_compatible(a, a)


def test_gender_not_wanted():
    a, b = compatible_pair()
    b = replace(b, interested_in={"man"})   # B is no longer interested in women
    assert not is_compatible(a, b)


def test_outside_age_range():
    a, b = compatible_pair()
    a = replace(a, max_age=20)
    assert not is_compatible(a, b)


def test_age_limits_are_inclusive():
    a, b = compatible_pair()
    a = replace(a, min_age=b.age, max_age=b.age)
    b = replace(b, min_age=a.age, max_age=a.age)
    assert is_compatible(a, b)


def test_different_looking_for():
    a, b = compatible_pair()
    b = replace(b, looking_for="something casual")
    assert not is_compatible(a, b)


def test_children_incompatible():
    a, b = compatible_pair()
    a = replace(a, wants_children="yes")
    b = replace(b, wants_children="no")
    assert not is_compatible(a, b)


def test_open_to_children_is_compatible():
    a, b = compatible_pair()
    a = replace(a, wants_children="yes")
    b = replace(b, wants_children="open")
    assert is_compatible(a, b)


def test_no_common_language():
    a, b = compatible_pair()
    b = replace(b, languages={"french"})
    assert not is_compatible(a, b)


def test_accents_are_ignored_when_comparing_languages():
    a, b = compatible_pair()
    a = replace(a, languages={"inglés"})
    b = replace(b, languages={"ingles"})
    assert is_compatible(a, b)


def test_different_open_relationship_stance():
    a, b = compatible_pair()
    b = replace(b, open_relationship=True)
    assert not is_compatible(a, b)


# --- scoring -----------------------------------------------------------
def test_affinity_stays_in_range():
    a, b = compatible_pair()
    assert 0 <= affinity(a, b) <= 100


def test_affinity_is_symmetric():
    a, b = compatible_pair()
    assert affinity(a, b) == affinity(b, a)


def test_more_shared_disciplines_scores_higher():
    a = make_user("A", disciplines={"painting", "dance"})
    few = make_user("B", gender="man", disciplines={"painting", "film"})
    many = make_user("C", gender="man", disciplines={"painting", "dance"})
    assert affinity(a, many) > affinity(a, few)


def test_city_scoring_ignores_case():
    a, b = compatible_pair()
    a = replace(a, city="MADRID")
    assert affinity(a, b) == 100


def test_city_scoring_ignores_accents():
    a, b = compatible_pair()
    a = replace(a, city="Cádiz")
    b = replace(b, city="cadiz")
    assert affinity(a, b) == 100


def test_discipline_scoring_ignores_accents():
    a, b = compatible_pair()
    a = replace(a, disciplines={"fotografía"})
    b = replace(b, disciplines={"fotografia"})
    assert affinity(a, b) == 100


def test_open_ended_option_is_supported():
    assert "open to see where things go" in LOOKING_FOR
    user = make_user(looking_for="open to see where things go")
    assert user.looking_for == "open to see where things go"


# --- platform ----------------------------------------------------------
def test_duplicate_names_are_rejected():
    platform = platform_with_pair()
    assert platform.add_user(make_user("A")) is False
    assert len(platform.users) == 2


def test_suggestions_are_sorted_high_to_low():
    platform = Platform()
    platform.add_user(make_user("A", disciplines={"painting", "dance"}))
    platform.add_user(make_user("B", gender="man",
                                interested_in={"woman"},
                                disciplines={"painting"}))
    platform.add_user(make_user("C", gender="man",
                                interested_in={"woman"},
                                disciplines={"painting", "dance"}))
    names = [other.name for _, other in platform.suggestions("A")]
    assert names == ["c", "b"]


def test_suggestions_for_unknown_user_raise():
    with pytest.raises(KeyError):
        Platform().suggestions("Nobody")


def test_matches_for_unknown_user_raise():
    with pytest.raises(KeyError):
        Platform().matches_for("Nobody")


def test_unilateral_like_is_not_a_match():
    platform = platform_with_pair()
    assert platform.like("A", "B") is LikeResult.LIKE
    assert platform.matches_for("A") == []


def test_mutual_like_is_a_match():
    platform = platform_with_pair()
    platform.like("A", "B")
    assert platform.like("B", "A") is LikeResult.MATCH
    assert platform.matches_for("A") == ["b"]
    assert platform.matches_for("B") == ["a"]


def test_like_to_unknown_user():
    platform = platform_with_pair()
    assert platform.like("A", "Z") is LikeResult.UNKNOWN_USER


def test_incompatible_like_is_not_stored():
    platform = platform_with_pair()
    platform.users["b"] = replace(platform.users["b"], looking_for="friendship")
    assert platform.like("A", "B") is LikeResult.INCOMPATIBLE
    assert ("a", "b") not in platform.likes


def test_update_user_changes_preferences():
    platform = platform_with_pair()
    updated = platform.update_user("A", looking_for="friendship",
                                   city="Bilbao")
    assert updated.looking_for == "friendship"
    assert updated.city == "bilbao"
    assert platform.get_user("A") is updated


def test_update_user_remaps_likes_after_a_rename():
    platform = platform_with_pair()
    platform.like("A", "B")
    platform.like("B", "A")

    updated = platform.update_user("A", name="C")

    assert updated.display_name == "C"
    assert not platform.has_user("A")
    assert platform.likes == {("c", "b"), ("b", "c")}
    assert platform.matches_for("C") == ["b"]
    assert platform.matches_for("B") == ["c"]


def test_update_user_with_invalid_value_keeps_the_profile():
    platform = platform_with_pair()
    with pytest.raises(ValueError):
        platform.update_user("A", looking_for="whatever")
    assert platform.get_user("A").looking_for == "long-term relationship"


def test_update_user_rejects_a_duplicate_name():
    platform = platform_with_pair()
    with pytest.raises(ValueError, match="already exists"):
        platform.update_user("A", name="B")
    assert platform.has_user("A")
    assert platform.has_user("B")


def test_delete_user_removes_the_profile_and_related_likes():
    platform = platform_with_pair()
    platform.add_user(make_user("C", gender="woman", interested_in={"man"}))
    platform.like("A", "B")
    platform.like("B", "A")
    platform.like("B", "C")

    assert platform.delete_user("A") is True
    assert not platform.has_user("A")
    assert platform.likes == {("b", "c")}
    assert platform.matches_for("B") == []


def test_delete_unknown_user_returns_false():
    platform = platform_with_pair()
    assert platform.delete_user("Nobody") is False
    assert len(platform.users) == 2


# --- automatic saving ---------------------------------------------------
def test_data_file_is_absolute():
    assert DATA_FILE.is_absolute()
    assert DATA_FILE.name == "users.json"


def test_creating_a_profile_saves_it_immediately(tmp_path, monkeypatch):
    answers = iter([
        "Pako", "1985-03-15", "Man", "Edinburgh", "Music, Cinema",
        "Italian, Spanish, English", "Open to see where things go", "Women",
        "28", "50", "No", "No", "Never", "Never",
    ])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    path = tmp_path / "users.json"

    user = create_user_interactive(Platform(), path)

    assert user is not None
    assert Platform.load(path).has_user("Pako")


def test_sending_a_like_saves_it_immediately(tmp_path, monkeypatch):
    answers = iter(["2", "B", "0"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    path = tmp_path / "users.json"

    user_menu(platform_with_pair(), "A", path)

    assert ("a", "b") in Platform.load(path).likes


def test_main_menu_suggests_logging_in_when_a_name_is_typed(
        tmp_path, monkeypatch, capsys):
    answers = iter(["A", "0"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    main_menu(platform_with_pair(), tmp_path / "users.json")

    assert "Choose 1) Log in first" in capsys.readouterr().out


def test_user_menu_suggests_sending_a_like_when_a_name_is_typed(
        tmp_path, monkeypatch, capsys):
    answers = iter(["B", "0"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    user_menu(platform_with_pair(), "A", tmp_path / "users.json")

    assert "Choose 2) Send a like first" in capsys.readouterr().out


def test_suggestions_explain_why_profiles_were_excluded(
        tmp_path, monkeypatch, capsys):
    platform = platform_with_pair()
    platform.users["b"] = replace(platform.users["b"], gender="other")
    answers = iter(["1", "0"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    user_menu(platform, "A", tmp_path / "users.json")

    output = capsys.readouterr().out
    assert "No compatible candidates" in output
    assert "excluded: A is not interested in people whose gender is 'other'" in output


def test_like_explains_why_profiles_are_incompatible(
        tmp_path, monkeypatch, capsys):
    platform = platform_with_pair()
    platform.users["b"] = replace(platform.users["b"], gender="other")
    answers = iter(["2", "B", "0"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    user_menu(platform, "A", tmp_path / "users.json")

    assert "not compatible: A is not interested in people whose gender is 'other'" in (
        capsys.readouterr().out
    )


def test_user_menu_edits_a_preference_and_saves_it(
        tmp_path, monkeypatch, capsys):
    platform = platform_with_pair()
    path = tmp_path / "users.json"
    answers = iter(["4", "7", "friendship", "0", "0"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    user_menu(platform, "A", path)

    assert platform.get_user("A").looking_for == "friendship"
    assert Platform.load(path).get_user("A").looking_for == "friendship"
    assert "Updated looking for: friendship" in capsys.readouterr().out


def test_user_menu_deletes_the_account_and_its_likes(
        tmp_path, monkeypatch, capsys):
    platform = platform_with_pair()
    platform.like("A", "B")
    path = tmp_path / "users.json"
    answers = iter(["5", "yes"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    user_menu(platform, "A", path)

    saved = Platform.load(path)
    assert not saved.has_user("A")
    assert saved.likes == set()
    assert "Your account has been deleted." in capsys.readouterr().out


def test_user_menu_can_cancel_deleting_the_account(
        tmp_path, monkeypatch, capsys):
    platform = platform_with_pair()
    answers = iter(["5", "no", "0"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))

    user_menu(platform, "A", tmp_path / "users.json")

    assert platform.has_user("A")
    assert "Account not deleted." in capsys.readouterr().out


# --- persistence -------------------------------------------------------
def test_save_and_load(tmp_path):
    platform = platform_with_pair()
    platform.like("A", "B")
    path = tmp_path / "data.json"
    platform.save(path)

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["likes"] == [["a", "b"]]

    loaded = Platform.load(path)
    assert set(loaded.users) == {"a", "b"}
    assert {user.name for user in loaded.users.values()} == {"a", "b"}
    assert loaded.likes == {("a", "b")}
    assert loaded.users["a"].disciplines == {"painting"}


def test_save_writes_every_text_field_in_lowercase(tmp_path):
    platform = Platform()
    platform.add_user(make_user("PAKO", city="EDINBURGH"))
    path = tmp_path / "data.json"
    platform.save(path)

    profile = json.loads(path.read_text(encoding="utf-8"))["users"][0]
    assert profile["name"] == "pako"
    assert profile["city"] == "edinburgh"
    assert all(value == value.lower() for value in profile["languages"])
    assert all(value == value.lower() for value in profile["disciplines"])


def test_save_leaves_no_temporary_files(tmp_path):
    path = tmp_path / "data.json"
    platform_with_pair().save(path)
    assert sorted(file.name for file in tmp_path.iterdir()) == ["data.json"]


def test_save_overwrites_without_corrupting_the_file(tmp_path):
    path = tmp_path / "data.json"
    platform = platform_with_pair()
    platform.save(path)
    platform.add_user(make_user("C"))
    platform.save(path)
    assert {user.name for user in Platform.load(path).users.values()} == {
        "a", "b", "c"
    }


def test_load_corrupt_json(tmp_path):
    path = tmp_path / "data.json"
    path.write_text("{this is not json", encoding="utf-8")
    with pytest.raises(InvalidDataError):
        Platform.load(path)


def test_load_missing_file(tmp_path):
    with pytest.raises(InvalidDataError):
        Platform.load(tmp_path / "does-not-exist.json")


def test_load_incomplete_schema(tmp_path):
    path = tmp_path / "data.json"
    path.write_text('{"users": []}', encoding="utf-8")
    with pytest.raises(InvalidDataError):
        Platform.load(path)


def test_load_invalid_user(tmp_path):
    path = tmp_path / "data.json"
    data = {"users": [{"name": "A"}], "likes": []}
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(InvalidDataError):
        Platform.load(path)


def test_load_profile_with_invalid_data(tmp_path):
    profile = make_user().to_dict()
    profile["gender"] = "cat"
    path = tmp_path / "data.json"
    path.write_text(json.dumps({"users": [profile], "likes": []}),
                    encoding="utf-8")
    with pytest.raises(InvalidDataError):
        Platform.load(path)


def test_load_duplicate_names_ignoring_case(tmp_path):
    first = make_user("Martin").to_dict()
    second = make_user("martin").to_dict()
    path = tmp_path / "data.json"
    path.write_text(json.dumps({"users": [first, second], "likes": []}),
                    encoding="utf-8")
    with pytest.raises(InvalidDataError):
        Platform.load(path)


def test_load_like_to_unknown_user(tmp_path):
    path = tmp_path / "data.json"
    platform_with_pair().save(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["likes"].append(["A", "Z"])
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(InvalidDataError):
        Platform.load(path)


def test_start_platform_without_file_uses_demo(tmp_path):
    platform = start_platform(tmp_path / "does-not-exist.json")
    assert len(platform.users) == len(create_demo_data().users)


def test_start_platform_loads_saved_data(tmp_path):
    path = tmp_path / "users.json"
    platform_with_pair().save(path)
    assert {user.name for user in start_platform(path).users.values()} == {
        "a", "b"
    }


def test_start_platform_moves_a_damaged_file_aside(tmp_path, capsys):
    path = tmp_path / "users.json"
    path.write_text("{broken", encoding="utf-8")

    platform = start_platform(path)

    assert len(platform.users) == len(create_demo_data().users)
    assert not path.exists()
    assert (tmp_path / "users.corrupt.json").exists()
    assert "Warning" in capsys.readouterr().out
