"""Unit tests for the i18n translation engine."""
import i18n


def test_polish_translation():
    assert i18n.t("nav.logout", "pl") == "Wyloguj"


def test_english_translation():
    assert i18n.t("nav.logout", "en") == "Log out"


def test_unknown_lang_falls_back_to_polish():
    # Unsupported language code → default (Polish)
    result = i18n.t("nav.logout", "xx")
    assert result == "Wyloguj"


def test_missing_key_returns_key_itself():
    key = "nonexistent.key.xyz"
    assert i18n.t(key, "pl") == key
    assert i18n.t(key, "en") == key


def test_string_interpolation():
    result = i18n.t("pagination.page_of", "pl", page=2, total=5)
    assert "2" in result
    assert "5" in result


def test_english_interpolation():
    result = i18n.t("pagination.page_of", "en", page=3, total=10)
    assert "3" in result
    assert "10" in result


def test_field_returns_polish_value_for_polish_lang():
    class Obj:
        name = "Wiertarka"
        name_en = "Drill"

    assert i18n.field(Obj(), "name", "pl") == "Wiertarka"


def test_field_returns_english_value_when_available():
    class Obj:
        name = "Wiertarka"
        name_en = "Drill"

    assert i18n.field(Obj(), "name", "en") == "Drill"


def test_field_falls_back_to_polish_when_english_missing():
    class Obj:
        name = "Wiertarka"
        name_en = None

    assert i18n.field(Obj(), "name", "en") == "Wiertarka"


def test_field_returns_empty_string_for_missing_attr():
    class Obj:
        pass

    assert i18n.field(Obj(), "name", "pl") == ""
