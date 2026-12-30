"""
Translations loaded from JSON files.

The files are in backend/locales/{lang}.json. They are loaded once at start.
"""
import json
from pathlib import Path

from fastapi import Request

SUPPORTED_LANGS: frozenset[str] = frozenset({"pl", "en"})
DEFAULT_LANG = "pl"

_translations: dict[str, dict[str, str]] = {}


def _load() -> None:
    locales_dir = Path(__file__).parent / "locales"
    for lang in SUPPORTED_LANGS:
        with (locales_dir / f"{lang}.json").open(encoding="utf-8") as f:
            _translations[lang] = json.load(f)


_load()


def get_lang(request: Request) -> str:
    """Return the active language code from the session (defaults to DEFAULT_LANG)."""
    lang = request.session.get("lang", DEFAULT_LANG)
    return lang if lang in SUPPORTED_LANGS else DEFAULT_LANG


def t(key: str, lang: str, **kwargs: str) -> str:
    """
    Look up *key* in *lang*, falling back to DEFAULT_LANG, then to the key itself.
    Supports Python str.format() interpolation via keyword arguments:
        t("confirm.delete_item", "en", name="Hammer")
    """
    text: str = (
        _translations.get(lang, {}).get(key)
        or _translations[DEFAULT_LANG].get(key, key)
    )
    return text.format(**kwargs) if kwargs else text


def field(obj: object, attr: str, lang: str) -> str:
    """
    Return the localised version of a DB content field.

    Looks for `{attr}_{lang}` first (e.g. name_en), falls back to `{attr}` (e.g. name).
    This lets admins leave the English fields blank and the Polish value is used instead.

    Example:
        field(item, "name", "en")   → item.name_en  (or item.name if name_en is empty)
        field(item, "name", "pl")   → item.name
    """
    localised = getattr(obj, f"{attr}_{lang}", None)
    if localised:
        return localised
    return getattr(obj, attr, "") or ""
