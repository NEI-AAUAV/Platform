"""Resolution of the ``year_display_format`` of a family role.

A role stores ``year_display_format`` as ``None`` when it does not define one
itself; the effective format is then the one of the nearest ancestor in the
role path that does. ``civil`` is only the fallback when nothing in the path
defines a format.

Role ids are materialized paths: ``.3.32.38.`` is ``.3.`` > ``.3.32.`` >
``.3.32.38.``.
"""

from typing import List, Mapping, Optional

YEAR_FORMAT_CIVIL = "civil"
YEAR_FORMAT_ACADEMIC = "academic"
YEAR_FORMATS = (YEAR_FORMAT_CIVIL, YEAR_FORMAT_ACADEMIC)
DEFAULT_YEAR_FORMAT = YEAR_FORMAT_CIVIL


def self_and_ancestor_paths(role_id: str) -> List[str]:
    """Return ``role_id`` and its ancestor paths, nearest first.

    ``".1.2.3."`` -> ``[".1.2.3.", ".1.2.", ".1."]``. Returns an empty list for
    an empty ``role_id``.
    """
    if not role_id:
        return []

    parts = role_id.rstrip(".").split(".")
    return [".".join(parts[:i]) + "." for i in range(len(parts), 0, -1) if i > 1]


def resolve_year_format(
    role_id: str, stored_formats: Mapping[str, Optional[str]]
) -> str:
    """Resolve the effective format of ``role_id``.

    ``stored_formats`` maps a role path to the value stored on that role, where
    ``None`` means "inherit from the parent".
    """
    for path in self_and_ancestor_paths(role_id):
        stored = stored_formats.get(path)
        if stored:
            return stored

    return DEFAULT_YEAR_FORMAT
