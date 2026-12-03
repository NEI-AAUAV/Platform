"""Resolution of a role's year display format along its materialised path."""

import pytest

from app.core.year_format import (
    DEFAULT_YEAR_FORMAT,
    resolve_year_format,
    self_and_ancestor_paths,
)


# --------------------------------------------------------------- path walking


@pytest.mark.parametrize(
    ("role_id", "expected"),
    [
        (".3.32.38.", [".3.32.38.", ".3.32.", ".3."]),
        (".3.", [".3."]),
        (".3", [".3."]),
        ("", []),
    ],
)
def test_paths_are_listed_from_the_role_up_to_its_root(role_id, expected) -> None:
    assert self_and_ancestor_paths(role_id) == expected


# ------------------------------------------------------------- format resolution


def test_role_without_a_format_inherits_the_one_of_its_parent() -> None:
    stored = {".3.": "academic", ".3.32.": None}

    assert resolve_year_format(".3.32.", stored) == "academic"


def test_own_format_overrides_the_inherited_one() -> None:
    stored = {".3.": "academic", ".3.32.": "civil"}

    assert resolve_year_format(".3.32.", stored) == "civil"


def test_resolution_walks_through_more_than_one_level() -> None:
    stored = {".3.": "academic", ".3.32.": None, ".3.32.38.": None}

    assert resolve_year_format(".3.32.38.", stored) == "academic"


def test_the_aauav_subtree_keeps_civil_years() -> None:
    # `.4.` AAUAv mandates run on the civil year, unlike the academic roots
    stored = {".3.": "academic", ".4.": "civil", ".4.1.": None, ".4.1.2.": None}

    assert resolve_year_format(".4.", stored) == "civil"
    assert resolve_year_format(".4.1.", stored) == "civil"
    assert resolve_year_format(".4.1.2.", stored) == "civil"


def test_nearest_ancestor_wins_over_a_further_one() -> None:
    stored = {".1.": "academic", ".1.2.": "civil", ".1.2.3.": None}

    assert resolve_year_format(".1.2.3.", stored) == "civil"


def test_format_falls_back_to_civil_when_nothing_in_the_path_defines_one() -> None:
    assert resolve_year_format(".1.2.", {".1.": None, ".1.2.": None}) == DEFAULT_YEAR_FORMAT
    assert resolve_year_format(".9.", {}) == DEFAULT_YEAR_FORMAT
    assert resolve_year_format("", {}) == DEFAULT_YEAR_FORMAT


def test_an_unknown_role_still_inherits_from_the_ancestors_it_has() -> None:
    # An assignment may point at a role that no longer exists
    assert resolve_year_format(".3.99.", {".3.": "academic"}) == "academic"
