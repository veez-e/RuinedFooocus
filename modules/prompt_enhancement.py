import re


SAFE_FIDELITY_SUFFIX = (
    "precise subject count, faithful spatial relationships, coherent natural "
    "lighting, realistic textures, clean composition"
)

_SAFE_SUFFIX_WORDS = {
    "ambient",
    "balanced",
    "cinematic",
    "clean",
    "coherent",
    "color",
    "composition",
    "contrast",
    "cool",
    "count",
    "depth",
    "detail",
    "detailed",
    "diffuse",
    "directional",
    "documentary",
    "dynamic",
    "exposure",
    "faithful",
    "field",
    "film",
    "focus",
    "framing",
    "grain",
    "hierarchy",
    "illustration",
    "lens",
    "light",
    "lighting",
    "material",
    "materials",
    "natural",
    "palette",
    "photo",
    "photograph",
    "photorealistic",
    "precise",
    "range",
    "realistic",
    "relationships",
    "render",
    "sharp",
    "shallow",
    "soft",
    "spatial",
    "studio",
    "subtle",
    "texture",
    "textures",
    "tonal",
    "tone",
    "visual",
    "warm",
}
_SAFE_SUFFIX_CONNECTORS = {"a", "an", "and", "for", "in", "of", "the", "to", "with"}


def _words(value):
    return set(re.findall(r"[a-z0-9]+", str(value or "").casefold()))


def safe_fidelity_prompt(source):
    source = str(source or "").strip()
    if not source:
        return ""
    if source.endswith((".", "!", "?", ";", ":")):
        suffix = SAFE_FIDELITY_SUFFIX[0].upper() + SAFE_FIDELITY_SUFFIX[1:]
        return f"{source} {suffix}"
    return f"{source.rstrip(' ,')}, {SAFE_FIDELITY_SUFFIX}"


def constrain_prompt_enhancement(source, candidate):
    """Return a prompt that cannot silently discard or invent scene entities.

    The local LLM may only preserve the source verbatim and append visual craft
    terms. Any rewrite, edit instruction, oversized response, or novel entity
    falls back to a deterministic fidelity suffix.
    """
    source = str(source or "").strip()
    candidate = str(candidate or "").strip()
    fallback = safe_fidelity_prompt(source)

    if not source or not candidate or not candidate.startswith(source):
        return fallback, True
    if len(candidate) > len(source) + 360:
        return fallback, True

    suffix = candidate[len(source):].strip(" ,.;:-")
    if not suffix:
        return fallback, True
    if any(mark in suffix for mark in ('"', "'", "“", "”", "‘", "’")):
        return fallback, True

    suffix_words = _words(suffix)
    if suffix_words - _SAFE_SUFFIX_WORDS - _SAFE_SUFFIX_CONNECTORS:
        return fallback, True

    return candidate, False
