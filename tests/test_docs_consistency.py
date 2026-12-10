"""Makes documentation drift fail the test suite.

The checks live in `tools/check_docs.py` so that the same code backs the
command line (`python tools/check_docs.py [--fix]`), this test and the
pre-commit hook. One implementation, three entry points -- a second copy of
these rules would be the very drift they exist to catch.
"""

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_checker():
    path = REPO_ROOT / "tools" / "check_docs.py"
    spec = importlib.util.spec_from_file_location("check_docs", path)
    assert spec and spec.loader, f"cannot load {path}"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checker = _load_checker()


@pytest.mark.parametrize("check", checker.CHECKS, ids=lambda c: c.__name__)
def test_documentation_matches_the_code(check) -> None:
    problems = check()
    assert not problems, "\n".join(["", *(f"  - {p}" for p in problems)])


def test_checker_has_something_to_check() -> None:
    """A guard that silently stops finding anything is worse than none.

    If a document is renamed, every check could start returning an empty list
    and the suite would stay green while nothing was being verified.
    """
    text = checker._read(checker.ARCHITECTURE)
    assert checker._service_rows(text), "no service table found — has the document moved?"
    assert checker._markdown_files(), "no markdown files found"
    assert checker._i18n_keys("web/src/lib/i18n/de.ts"), "no German translations found"
    assert checker._event_names("publish"), "no published events found"
    assert checker._event_names("subscribe"), "no event subscriptions found"
