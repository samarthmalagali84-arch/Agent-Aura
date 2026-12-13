"""Language policy shared by recognition, prompting, and local speech."""
from __future__ import annotations

ALLOWED_LANGUAGE_CODES = frozenset({
    "en", "as", "bn", "brx", "doi", "gu", "hi", "kn", "ks", "kok",
    "mai", "ml", "mni", "mr", "ne", "or", "pa", "sa", "sat", "sd",
    "ta", "te", "ur",
})

ALLOWED_LANGUAGE_NAMES = (
    "English, Assamese, Bengali, Bodo, Dogri, Gujarati, Hindi, Kannada, "
    "Kashmiri, Konkani, Maithili, Malayalam, Manipuri, Marathi, Nepali, "
    "Odia, Punjabi, Sanskrit, Santali, Sindhi, Tamil, Telugu, and Urdu"
)


def normalise_language_code(code: str) -> str:
    """Return a lower-case base language code such as ``en`` or ``hi``."""
    return (code or "").strip().lower().replace("_", "-").split("-")[0]


def is_allowed_language(code: str) -> bool:
    return normalise_language_code(code) in ALLOWED_LANGUAGE_CODES


def language_instruction() -> str:
    return (
        "[LANGUAGE POLICY]\n"
        f"You may understand and answer only in {ALLOWED_LANGUAGE_NAMES}. "
        "English is allowed. Do not speak, translate into, or continue a "
        "conversation in any language from outside this list. If the user "
        "uses an unsupported language, answer briefly in English: "
        "\"I can communicate only in English or an Indian language.\" "
        "Do not guess an unsupported language from a short or unclear utterance. "
        "Never mix languages in one reply.\n"
    )
