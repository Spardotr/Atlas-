"""Guards for the module boundaries in CLAUDE.md."""

import ast
import re
from pathlib import Path

import pytest

MODULES_DIR = Path(__file__).resolve().parents[1] / "app" / "modules"
MODULES = sorted(p.name for p in MODULES_DIR.iterdir() if p.is_dir() and not p.name.startswith("_"))

# Tables each module may query. Everything else goes through the owner's service.
OWNED_TABLES = {
    "applications": {"application"},
    "calls": {"open_call", "call_alert"},
    "catalog": {"seedbed", "research_line", "product"},
    "identity": {"app_user"},
    "imports": set(),
    "metrics": {
        "analytics.application_fact",
        "analytics.application_response_time",
        "analytics.seedbed_record",
    },
    "notifications": {"outbox_email"},
    "privacy": {"consent"},
}
# SQL keywords are uppercase in this codebase; Python's lowercase "from" never matches.
TABLE_REFERENCE = re.compile(r"\b(?:FROM|JOIN|INTO|UPDATE)\s+([a-z_][a-z_.]*)")


@pytest.mark.parametrize("module", MODULES)
def test_modules_only_import_other_modules_through_their_service(module):
    offending = []
    for path in (MODULES_DIR / module).rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("app.modules."):
                parts = node.module.split(".")
                other = parts[2]
                if other != module and parts[3:4] not in (["service"], ["templates"]):
                    offending.append(f"{path.name}: {node.module}")
    assert offending == []


@pytest.mark.parametrize("module", MODULES)
def test_repositories_only_query_their_own_tables(module):
    repository = MODULES_DIR / module / "repository.py"
    if not repository.exists():
        return
    referenced = {match.lower() for match in TABLE_REFERENCE.findall(repository.read_text(encoding="utf-8"))}
    assert referenced <= OWNED_TABLES[module]
