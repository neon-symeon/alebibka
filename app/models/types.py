"""Validation types for text fields: one place that decides how text is stored."""

import re
import unicodedata
from typing import Annotated, Any

from pydantic import BeforeValidator, StringConstraints

StrippedStr = Annotated[str, StringConstraints(strip_whitespace=True)]


def to_camel_case(value: Any) -> Any:
    """Join words split by spaces, "-" or "_": "przekąski na mecz" -> "przekąskiNaMecz".

    A word in capitals is lowered first, so "BEZ GLUTENU" -> "bezGlutenu" and
    "BEZGLUTENU" -> "bezglutenu": camelCase is the goal, all-lowercase is the fallback.
    """
    if not isinstance(value, str):
        return value
    words = [word for word in re.split(r"[\s_\-]+", value) if word]
    words = [word.lower() if word.isupper() else word for word in words]
    if not words:
        return ""
    first, *rest = words
    return first[0].lower() + first[1:] + "".join(w[0].upper() + w[1:] for w in rest)


# A lowercase letter first, then letters and digits; \p{..} are Unicode classes,
# so Polish letters pass ("żurek", "przekąskiNaMecz").
CamelCaseStr = Annotated[
    str,
    BeforeValidator(to_camel_case),
    StringConstraints(pattern=r"^\p{Ll}[\p{L}\p{N}]*$"),
]


# Latin letters that NFKD does not split into a base letter and an accent, so the
# ASCII step below would drop them; checked with unicodedata on Python 3.13.
_LETTERS_WITHOUT_ASCII_BASE = str.maketrans(
    {
        "ł": "l", "Ł": "L", "ß": "ss", "æ": "ae", "Æ": "AE", "ø": "o", "Ø": "O",
        "œ": "oe", "Œ": "OE", "đ": "d", "Đ": "D", "ð": "d", "Ð": "D", "þ": "th",
        "Þ": "TH", "ı": "i",
    }
)  # fmt: skip


def slugify(value: Any) -> Any:
    """Make a page address from text: "Żurek z białą kiełbasą" -> "zurek-z-biala-kielbasa".

    Latin letters become ASCII ("Crème brûlée" -> "creme-brulee", "ß" -> "ss");
    other scripts (Greek, Cyrillic) are dropped, so such a title needs its slug typed.
    """
    if not isinstance(value, str):
        return value
    value = value.translate(_LETTERS_WITHOUT_ASCII_BASE)
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


# Lowercase ASCII words joined by single "-": safe in a URL, readable in Google.
SlugStr = Annotated[
    str,
    BeforeValidator(slugify),
    StringConstraints(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"),
]


def blank_to_none(value: Any) -> Any:
    """Strip text; empty text means "not given", which is always None."""
    if isinstance(value, str):
        return value.strip() or None
    return value


# Optional text: None is the one way to say "not given"; "" and "  " become None.
OptionalText = Annotated[str | None, BeforeValidator(blank_to_none)]
