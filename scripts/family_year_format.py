#!/usr/bin/env python3
"""Maintain ``year_display_format`` on family roles.

Mandates run over an academic year, but the stored ``year`` is a single
two-digit number, so a badge reads "2022" instead of "22/23". The format is a
per-role display setting that a role inherits from the nearest ancestor that
defines one.

Two modes:

``set`` (default)
    Set ``academic`` on every in-scope role that does not already resolve to it.

``prune``
    Clear the value of every in-scope role that only repeats the format its
    parent already resolves to, so the hierarchy becomes the single source of
    truth and a later change to a root propagates down. Organization roots keep
    their explicit value, so ``.4.`` AAUAv stays deliberately civil.

Neither mode changes what any role *displays*. Nothing is written unless
``--apply`` is passed.

Usage::

    python scripts/family_year_format.py --token "$TOKEN"
    python scripts/family_year_format.py --token "$TOKEN" --apply
    python scripts/family_year_format.py --root .3. --depth 3 --apply
    python scripts/family_year_format.py --mode prune --root . --token "$TOKEN"
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, Iterator, Optional, Sequence

DEFAULT_BASE_URL = "https://nei.web.ua.pt"
TOKEN_ENV_VAR = "FAMILY_API_TOKEN"
API_PREFIX = "/api/family/v1"
PAGE_SIZE = 500
REQUEST_TIMEOUT = 30
ACADEMIC = "academic"
CIVIL = "civil"
MODE_SET = "set"
MODE_PRUNE = "prune"
#: Path depth of an organization root: ".4." has one segment.
ROOT_DEPTH = 1
#: Field carrying the value stored on the role itself; absent on an older API.
OWN_FIELD = "year_display_format_own"

#: Organization roots whose subtrees hold mandate roles.
#: ".1." Faina, ".2." NEI, ".3." AETTUA.
DEFAULT_ROOTS = (".1.", ".2.", ".3.")


class FamilyApiError(RuntimeError):
    """Raised when the family API answers with an error status."""


class FamilyApi:
    """Minimal client for the endpoints this script needs."""

    def __init__(self, base_url: str, token: Optional[str]) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = token

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[dict[str, Any]] = None,
        body: Optional[dict[str, Any]] = None,
    ) -> Any:
        url = f"{self._base_url}{API_PREFIX}{path}"
        if params:
            clean = {k: v for k, v in params.items() if v is not None}
            url = f"{url}?{urllib.parse.urlencode(clean)}"

        data = json.dumps(body).encode() if body is not None else None
        headers = {"Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"

        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
                payload = response.read()
                return json.loads(payload) if payload else None
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:300]
            raise FamilyApiError(f"{method} {path} -> HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise FamilyApiError(f"{method} {path} -> {exc.reason}") from exc

    def _paginate(self, path: str, params: Optional[dict[str, Any]] = None) -> Iterator[dict]:
        skip = 0
        while True:
            page = self._request(
                "GET", path, params={**(params or {}), "skip": skip, "limit": PAGE_SIZE}
            )
            items = page.get("items", [])
            yield from items
            skip += len(items)
            if len(items) < PAGE_SIZE or skip >= page.get("total", 0):
                return

    def list_roles(self) -> list[dict]:
        return list(self._paginate("/role/"))

    def set_year_format(self, role_id: str, year_display_format: Optional[str]) -> dict:
        """Store ``year_display_format`` on a role; ``None`` means "inherit"."""
        return self._request(
            "PUT",
            f"/role/{role_id}",
            body={"year_display_format": year_display_format},
        )


@dataclass(frozen=True)
class Change:
    """One role whose display format would change."""

    role_id: str
    name: str
    before: str
    after: Optional[str]  # None clears the value, making the role inherit


def depth_of(role_id: str) -> int:
    """Number of path segments: '.3.' is 1, '.3.33.' is 2."""
    return len([part for part in role_id.split(".") if part])


def is_in_scope(role_id: str, roots: Sequence[str], depth: Optional[int]) -> bool:
    if not role_id:
        return False
    if depth is not None and depth_of(role_id) > depth:
        return False
    return any(role_id.startswith(root) for root in roots)


def plan_changes(
    roles: Sequence[dict], roots: Sequence[str], depth: Optional[int]
) -> list[Change]:
    """List the in-scope roles that are not already academic."""
    changes = []
    for role in roles:
        role_id = role_id_of(role)
        if not is_in_scope(role_id, roots, depth):
            continue

        before = role.get("year_display_format") or "civil"
        if before == ACADEMIC:
            continue

        changes.append(
            Change(
                role_id=role_id,
                name=role.get("name") or "(sem nome)",
                before=before,
                after=ACADEMIC,
            )
        )

    return sorted(changes, key=lambda change: change.role_id)


def role_id_of(role: dict) -> str:
    return role.get("id") or role.get("_id") or ""


def parent_of(role_id: str) -> str:
    """Parent path of a role id: '.3.32.38.' -> '.3.32.'; '' for a root."""
    parts = [part for part in role_id.split(".") if part]
    if len(parts) <= ROOT_DEPTH:
        return ""
    return "." + ".".join(parts[:-1]) + "."


def stored_format_of(role: dict) -> Optional[str]:
    """The format stored on a role, as the API reports it.

    An API that already serves this branch sends ``year_display_format_own``
    (null when the role inherits). An older one does not send it at all, and
    every role there carries an explicit value, so the resolved field *is* the
    stored one. This lets the plan be read before the API is deployed.
    """
    if OWN_FIELD in role:
        return role.get(OWN_FIELD)
    return role.get("year_display_format")


def plan_prune(
    roles: Sequence[dict], roots: Sequence[str], depth: Optional[int]
) -> list[Change]:
    """List in-scope roles whose stored value only repeats their parent's.

    Uses the format each role already reports as resolved, so the plan never
    changes what a role displays. Organization roots are left alone: their
    explicit value is what the rest of the subtree inherits.
    """
    resolved: Dict[str, str] = {
        role_id_of(role): role.get("year_display_format") or CIVIL for role in roles
    }

    changes = []
    for role in roles:
        role_id = role_id_of(role)
        if not is_in_scope(role_id, roots, depth):
            continue

        stored = stored_format_of(role)
        if not stored:
            continue  # already inherits

        parent_id = parent_of(role_id)
        if not parent_id:
            continue  # a root's value is the one everything below inherits

        if resolved.get(parent_id) != stored:
            continue  # the value differs from the parent's: it is meaningful

        changes.append(
            Change(role_id=role_id, name=role.get("name") or "(sem nome)", before=stored, after=None)
        )

    return sorted(changes, key=lambda change: change.role_id)


def print_plan(changes: Sequence[Change]) -> None:
    if not changes:
        print("Nothing to change: every role in scope is already as intended.")
        return

    header = "role id"
    width = max(len(header), *(len(change.role_id) for change in changes))
    print(f"{header.ljust(width)}  nome                            antes -> depois")
    for change in changes:
        print(
            f"{change.role_id.ljust(width)}  {change.name[:30].ljust(30)}  "
            f"{change.before} -> {change.after or 'inherit'}"
        )
    print(f"\n{len(changes)} role(s) to update.")


def supports_inheriting(roles: Sequence[dict]) -> bool:
    """Whether the API stores "no format of my own" at all.

    An API serving the older schema never sends the field and rejects a null
    value, so pruning against it would only produce HTTP 422s.
    """
    return any(OWN_FIELD in role for role in roles)


def apply_changes(api: FamilyApi, changes: Sequence[Change]) -> None:
    for change in changes:
        api.set_year_format(change.role_id, change.after)
        print(f"updated {change.role_id} ({change.name}) -> {change.after or 'inherit'}")
    print(f"\n{len(changes)} role(s) updated.")


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument(
        "--mode",
        choices=(MODE_SET, MODE_PRUNE),
        default=MODE_SET,
        help=(
            f"'{MODE_SET}': write the academic format on in-scope roles. "
            f"'{MODE_PRUNE}': clear values that only repeat the parent's, so the "
            "role inherits instead (what each role displays stays the same)."
        ),
    )
    parser.add_argument(
        "--token",
        help=(
            "JWT with manager-family or admin scope. Prefer leaving this out and "
            f"exporting {TOKEN_ENV_VAR} instead, so the token stays out of your shell history."
        ),
    )
    parser.add_argument(
        "--token-file",
        help=f"read the JWT from this file instead of --token or ${TOKEN_ENV_VAR}",
    )
    parser.add_argument(
        "--root",
        action="append",
        dest="roots",
        help=f"role path prefix to rewrite, repeatable (default: {' '.join(DEFAULT_ROOTS)})",
    )
    parser.add_argument(
        "--depth",
        type=int,
        default=None,
        help="deepest path level to rewrite (default: all descendants)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="actually write the format (default: dry run)",
    )
    return parser.parse_args(argv)


def resolve_token(args: argparse.Namespace) -> Optional[str]:
    """Take the token from --token-file, --token, or the environment, in that order."""
    if args.token_file:
        with open(args.token_file, encoding="utf-8") as handle:
            return handle.read().strip() or None
    return args.token or os.environ.get(TOKEN_ENV_VAR) or None


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    token = resolve_token(args)
    if not token:
        print(
            f"error: no token. Pass --token, --token-file, or export {TOKEN_ENV_VAR} "
            "(needs manager-family or admin scope).",
            file=sys.stderr,
        )
        return 2

    if args.depth is not None and args.depth < 1:
        print("error: --depth must be at least 1.", file=sys.stderr)
        return 2

    roots = tuple(args.roots) if args.roots else DEFAULT_ROOTS
    api = FamilyApi(args.base_url, token)

    try:
        roles = api.list_roles()
    except FamilyApiError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.mode == MODE_PRUNE:
        changes = plan_prune(roles, roots, args.depth)
    else:
        changes = plan_changes(roles, roots, args.depth)
    print_plan(changes)

    if not changes:
        return 0

    if not args.apply:
        print("dry run - nothing was written. Re-run with --apply to write the format.")
        return 0

    if args.mode == MODE_PRUNE and not supports_inheriting(roles):
        print(
            f"error: this API does not report '{OWN_FIELD}', so it still requires a "
            "format on every role and would reject a null one. Deploy the API that "
            "makes the field nullable first.",
            file=sys.stderr,
        )
        return 1

    try:
        apply_changes(api, changes)
    except FamilyApiError as exc:
        print(f"error while applying: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
