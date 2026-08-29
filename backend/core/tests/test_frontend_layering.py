"""The frontend's import boundary, checked from the test suite that always runs.

The storefront is layered: React components import services, services compose controllers, and
`frontend/src/lib/controllers/` is the only directory allowed to name a symbol out of
`frontend/src/lib/api/generated/`. orval rewrites that generated tree from the OpenAPI document
whenever the backend contract moves, so a component that imports a generated hook directly is
coupled to a file nobody edits by hand and everybody regenerates.

`frontend/eslint.config.mjs` enforces the same rule with `no-restricted-imports` and is the
version a frontend developer sees, in their editor, as they type the bad import. This test is the
version that runs when node_modules is not installed: `npm run lint` needs a dependency tree that
CI for the Python half has no reason to fetch, and a rule that only holds where the toolchain
happens to be present is not a rule. The two are deliberately redundant.

Matching is textual, over import and re-export statements only, because that is the whole
vocabulary for reaching another module in ES modules: there is no dynamic path into a generated
hook that would compile under `verbatimModuleSyntax` and `strict`.
"""

from __future__ import annotations

import re
from pathlib import Path

from core.repo import repo_root, requires_checkout

# Resolved by what the directory contains rather than by counting parents: the backend
# container's Django tree is `/app`, so `parents[3]` there is `/`. See `core/repo.py`.
pytestmark = requires_checkout

REPO_ROOT = repo_root()
FRONTEND_SRC = REPO_ROOT / "frontend" / "src"

GENERATED = FRONTEND_SRC / "lib" / "api" / "generated"
CONTROLLERS = FRONTEND_SRC / "lib" / "controllers"
SERVICES = FRONTEND_SRC / "lib" / "services"

# `import ... from "x"`, `export ... from "x"`, and the bare `import "x"` side-effect form. The
# quote style is captured so that a single-quoted specifier is read as well: nothing in this tree
# uses one today, and the guard should not depend on that staying true.
MODULE_SPECIFIER = re.compile(
    r"""(?:^|\n)\s*(?:import|export)\b[^;\n]*?from\s*(['"])(?P<path>[^'"]+)\1"""
    r"""|(?:^|\n)\s*import\s*(['"])(?P<bare>[^'"]+)\3""",
    re.VERBOSE,
)

# Both ways to spell the generated tree: through the `@/` alias that tsconfig maps to `src/`, and
# relatively, which is what an editor's auto-import offers first.
REACHES_GENERATED = re.compile(r"(?:^|/)lib/api/generated(?:/|$)|(?:^|/)api/generated(?:/|$)")


def _typescript_sources(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob("*.ts*") if path.suffix in {".ts", ".tsx"})


def _imports(source: str) -> list[str]:
    return [
        match.group("path") or match.group("bare")
        for match in MODULE_SPECIFIER.finditer(source)
    ]


def _relative(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


def test_the_generated_client_is_reachable_only_from_controllers() -> None:
    offences: list[str] = []
    for path in _typescript_sources(FRONTEND_SRC):
        if path.is_relative_to(GENERATED) or path.is_relative_to(CONTROLLERS):
            continue
        for specifier in _imports(path.read_text(encoding="utf-8")):
            if REACHES_GENERATED.search(specifier):
                offences.append(f"{_relative(path)}: imports {specifier}")

    assert not offences, (
        "The generated API client is reachable only from frontend/src/lib/controllers/. "
        "Import the service that owns the call, or add the controller wrapper it is missing.\n  "
        + "\n  ".join(offences)
    )


def test_services_do_not_reach_past_the_controllers() -> None:
    """The second half of the same boundary, stated separately because it fails differently.

    A component importing a generated hook is a coupling mistake. A SERVICE importing one is worse:
    it is the layer that exists to absorb the change, so a service that skips its controller both
    couples itself and hides the fact that a wrapper is missing.
    """
    offences: list[str] = []
    for path in _typescript_sources(SERVICES):
        for specifier in _imports(path.read_text(encoding="utf-8")):
            if REACHES_GENERATED.search(specifier):
                offences.append(f"{_relative(path)}: imports {specifier}")

    assert not offences, (
        "A service must go through frontend/src/lib/controllers/, never straight to the "
        "generated client.\n  " + "\n  ".join(offences)
    )


def test_every_orval_tag_has_a_controller() -> None:
    """The controller directory mirrors orval's `tags-split` output, tag for tag.

    orval writes one directory per OpenAPI tag plus `model/`. When the backend grows a tag, this
    fails and names it, which is the moment to decide what the storefront does with it: the
    alternative is a tag that only ever gets called from wherever someone first needed it.
    """
    tags = sorted(
        directory.name for directory in GENERATED.iterdir() if directory.is_dir()
    )
    controllers = sorted(path.stem for path in CONTROLLERS.glob("*.ts"))
    missing = [tag for tag in tags if tag not in controllers]

    assert not missing, (
        "orval generated these tags with no controller module beside them: "
        + ", ".join(missing)
        + ". Add frontend/src/lib/controllers/<tag>.ts, one wrapper per operation."
    )
