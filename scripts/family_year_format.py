#!/usr/bin/env python3
"""Set ``year_display_format`` to ``academic`` on family roles.

Mandates run over an academic year, but the stored ``year`` is a single
two-digit number, so a badge reads "2022" instead of "22/23". The format is a
per-role display setting that is inherited by sub-roles, so writing it on the
organization roots is enough for every badge under them.

Nothing is written unless ``--apply`` is passed.

Usage::

    python scripts/family_year_format.py --token "$TOKEN"
    python scripts/family_year_format.py --token "$TOKEN" --apply
    python scripts/family_year_format.py --root .3. --depth 3 --apply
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
from typing import Any, Iterator, Optional, Sequence

DEFAULT_BASE_URL = "https://nei.web.ua.pt"
TOKEN_ENV_VAR = "FAMILY_API_TOKEN"
API_PREFIX = "/api/family/v1"
PAGE_SIZE = 500
REQUEST_TIMEOUT = 30
ACADEMIC = "academic"

#: Organization roots whose subtrees hold mandate roles.
#: ".1." Faina, ".2." NEI, ".3." AETTUA.
DEFAULT_ROOTS = (".1.", ".2.", ".3.")

#: How many path segments below the root are rewritten. Depth 2 covers the root
#: and its bodies (".3." and ".3.33."), which is enough for inheritance to carry
#: the format down to the individual positions.
DEFAULT_DEPTH = 2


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

    def set_year_format(self, role_id: str, year_display_format: str) -> dict:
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
    after: str


def depth_of(role_id: str) -> int:
    """Number of path segments: '.3.' is 1, '.3.33.' is 2."""
    return len([part for part in role_id.split(".") if part])


def is_in_scope(role_id: str, roots: Sequence[str], depth: int) -> bool:
    if not role_id:
        return False
    if depth_of(role_id) > depth:
        return False
    return any(role_id.startswith(root) for root in roots)


def plan_changes(roles: Sequence[dict], roots: Sequence[str], depth: int) -> list[Change]:
    """List the in-scope roles that are not already academic."""
    changes = []
    for role in roles:
        role_id = role.get("id") or role.get("_id") or ""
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


def print_plan(changes: Sequence[Change]) -> None:
    if not changes:
        print("Every role in scope already uses the academic format.")
        return

    width = max(len(change.role_id) for change in changes)
    print(f"{'role id'.ljust(width)}  nome                            antes -> depois")
    for change in changes:
        print(
            f"{change.role_id.ljust(width)}  {change.name[:30].ljust(30)}  "
            f"{change.before} -> {change.after}"
        )
    print(f"\n{len(changes)} role(s) to update.")


def apply_changes(api: FamilyApi, changes: Sequence[Change]) -> None:
    for change in changes:
        api.set_year_format(change.role_id, change.after)
        print(f"updated {change.role_id} ({change.name})")
    print(f"\n{len(changes)} role(s) updated.")


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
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
        default=DEFAULT_DEPTH,
        help=f"deepest path level to rewrite (default: {DEFAULT_DEPTH})",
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

    if args.depth < 1:
        print("error: --depth must be at least 1.", file=sys.stderr)
        return 2

    roots = tuple(args.roots) if args.roots else DEFAULT_ROOTS
    api = FamilyApi(args.base_url, token)

    try:
        roles = api.list_roles()
    except FamilyApiError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    changes = plan_changes(roles, roots, args.depth)
    print_plan(changes)

    if not changes:
        return 0

    if not args.apply:
        print("dry run - nothing was written. Re-run with --apply to write the format.")
        return 0

    try:
        apply_changes(api, changes)
    except FamilyApiError as exc:
        print(f"error while applying: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
