"""tools/release.py: the one way `release` moves.

The pure checks are tested directly; the flow is tested with a fake `run`
that records every command, so a regression (a force push, a missed check,
a wrong order) fails here and not on a parent's box.
"""

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load():
    path = REPO_ROOT / "tools" / "release.py"
    spec = importlib.util.spec_from_file_location("release_tool", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rel = _load()

CHANGELOG = (
    "# C\n\n## [Unreleased]\n\n### Behoben\n\n- Etwas.\n\n"
    "## [0.4.1-beta] — 2026-06-11\n\n- alt\n"
)
NOTES = "# N\n\n## [Unreleased]\n\n- Neu für Eltern.\n\n## [0.4.1-beta] — 2026-06-11\n\n- alt\n"
PYPROJECT = '[project]\nname = "tonado"\nversion = "0.4.1-beta"\n'
PACKAGE_JSON = '{\n\t"name": "web",\n\t"version": "0.4.1-beta"\n}\n'
PACKAGE_LOCK = (
    '{\n\t"name": "web",\n\t"version": "0.4.1-beta",\n\t"packages": {\n\t\t"": {\n'
    '\t\t\t"version": "0.4.1-beta"\n\t\t},\n\t\t"node_modules/x": {\n\t\t\t"version": "1.0.0"\n'
    '\t\t}\n\t}\n}\n'
)
README = (
    "[![V](https://img.shields.io/badge/version-0.4.1--beta-blue.svg)](C.md)\n\n"
    "## Status\n\n**Beta (v0.4.1).** Text.\n"
)


# --- pure checks -------------------------------------------------------------


def test_version_must_go_up() -> None:
    rel.check_version_bumped("0.4.1-beta", "0.4.2-beta")
    rel.check_version_bumped("0.4.1-beta", "0.4.1")  # final beats its own beta
    for same_or_lower in ("0.4.1-beta", "0.4.0-beta", "0.3.9"):
        with pytest.raises(rel.ReleaseError):
            rel.check_version_bumped("0.4.1-beta", same_or_lower)


def test_version_numbers_compare_as_numbers_not_text() -> None:
    rel.check_version_bumped("0.4.9-beta", "0.4.10-beta")


@pytest.mark.parametrize("bad", ["v0.4.2", "0.4", "0.4.2-rc1", "latest", ""])
def test_version_format_is_strict(bad: str) -> None:
    with pytest.raises(rel.ReleaseError):
        rel.parse_version(bad)


def test_promote_unreleased_opens_a_new_empty_section() -> None:
    out = rel.promote_unreleased(CHANGELOG, "0.4.2-beta", "2026-12-15", what="C")
    assert out.index("## [Unreleased]") < out.index("## [0.4.2-beta] — 2026-12-15")
    assert out.index("## [0.4.2-beta]") < out.index("- Etwas.") < out.index("## [0.4.1-beta]")


def test_promote_unreleased_refuses_empty_and_duplicate() -> None:
    with pytest.raises(rel.ReleaseError, match="leer"):
        rel.promote_unreleased("## [Unreleased]\n\n## [0.4.1-beta] — x\n", "0.4.2", "d", what="C")
    with pytest.raises(rel.ReleaseError, match="existiert schon"):
        rel.promote_unreleased(CHANGELOG, "0.4.1-beta", "d", what="C")
    with pytest.raises(rel.ReleaseError, match="fehlt"):
        rel.promote_unreleased("# nothing\n", "0.4.2", "d", what="C")


def test_bump_pyproject_changes_only_the_version_line() -> None:
    out = rel.bump_pyproject(PYPROJECT, "0.4.2-beta")
    assert out == PYPROJECT.replace("0.4.1-beta", "0.4.2-beta")


def test_push_is_atomic_never_forced_and_tag_is_exact() -> None:
    plain = rel.push_command(None)
    assert plain[:4] == ["git", "push", "--atomic", "origin"]
    assert "main:release" in plain
    tagged = rel.push_command("v0.4.2-beta")
    assert tagged[-1] == "refs/tags/v0.4.2-beta:refs/tags/v0.4.2-beta"
    for cmd in (plain, tagged):
        assert not any(a.startswith("--force") or a.startswith("+") or a == "--tags" for a in cmd)


# --- the flow, with a recorded fake ---------------------------------------------


class FakeRepo:
    """Answers git/pytest calls; each field can be flipped to provoke a refusal."""

    def __init__(self, **kw) -> None:
        self.branch = kw.get("branch", "main")
        self.dirty = kw.get("dirty", "")
        self.head = kw.get("head", "aaa")
        self.origin_main = kw.get("origin_main", "aaa")
        self.release_is_ancestor = kw.get("release_is_ancestor", True)
        self.tag_exists = kw.get("tag_exists", "")
        self.src_time = kw.get("src_time", "100")
        self.build_time = kw.get("build_time", "200")
        self.gates_ok = kw.get("gates_ok", True)
        self.push_ok = kw.get("push_ok", True)
        self.calls: list[list[str]] = []

    def __call__(self, cmd: list[str]) -> tuple[str, int]:
        self.calls.append(cmd)
        if cmd[0] != "git":
            return ("", 0 if self.gates_ok else 1)
        op = cmd[1]
        if op == "rev-parse" and "--abbrev-ref" in cmd:
            return self.branch, 0
        if op == "rev-parse":
            return (self.origin_main if cmd[2] == "origin/main" else self.head), 0
        if op == "status":
            return self.dirty, 0
        if op == "merge-base":
            return "", 0 if self.release_is_ancestor else 1
        if op == "tag" and "--list" in cmd:
            return self.tag_exists, 0
        if op == "ls-remote" and "--tags" in cmd:
            return "", 0
        if op == "ls-remote":
            return f"{self.head}\trefs/heads/release", 0
        if op == "log":
            return (self.src_time if "web/src" in cmd else self.build_time), 0
        if op == "push":
            return "rejected", (0 if self.push_ok else 1)
        return "", 0


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")
    (tmp_path / "WAS-IST-NEU.md").write_text(NOTES, encoding="utf-8")
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "package.json").write_text(PACKAGE_JSON, encoding="utf-8")
    (tmp_path / "web" / "package-lock.json").write_text(PACKAGE_LOCK, encoding="utf-8")
    (tmp_path / "README.md").write_text(README, encoding="utf-8")
    return tmp_path


def _go(root: Path, repo: FakeRepo, *, tag_it=False, dry_run=False, answer=True):
    return rel.release(
        version="0.4.2-beta", tag_it=tag_it, dry_run=dry_run,
        confirm=lambda _q: answer, run=repo, root=root, today="2026-12-15",
    )


def _pushes(repo: FakeRepo) -> list[list[str]]:
    return [c for c in repo.calls if c[:2] == ["git", "push"]]


def test_happy_path_bumps_commits_pushes_once(root: Path) -> None:
    repo = FakeRepo()
    log = _go(root, repo)
    assert "pyproject" not in "".join(log) and "ausgeliefert" in log[-1]
    assert 'version = "0.4.2-beta"' in (root / "pyproject.toml").read_text(encoding="utf-8")
    assert "## [0.4.2-beta] — 2026-12-15" in (root / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [0.4.2-beta] — 2026-12-15" in (root / "WAS-IST-NEU.md").read_text(encoding="utf-8")
    assert len(_pushes(repo)) == 1
    ops = [c[1] for c in repo.calls if c[0] == "git"]
    assert ops.index("commit") < ops.index("push")


def test_tag_is_created_after_the_commit_and_pushed_with_it(root: Path) -> None:
    repo = FakeRepo()
    _go(root, repo, tag_it=True)
    ops = [c[1] for c in repo.calls if c[0] == "git"]
    assert ops.index("commit") < ops.index("tag", ops.index("commit")) < ops.index("push")
    assert _pushes(repo)[0][-1] == "refs/tags/v0.4.2-beta:refs/tags/v0.4.2-beta"


def test_dry_run_checks_everything_and_changes_nothing(root: Path) -> None:
    repo = FakeRepo()
    _go(root, repo, dry_run=True)
    assert not _pushes(repo)
    assert 'version = "0.4.1-beta"' in (root / "pyproject.toml").read_text(encoding="utf-8")
    assert any(c[0] != "git" for c in repo.calls), "tests and doc guard must run"


@pytest.mark.parametrize(
    "kw, message",
    [
        ({"branch": "feature"}, "Nicht auf `main`"),
        ({"dirty": " M core/x.py"}, "uncommittete"),
        ({"head": "bbb"}, "nicht gleich `origin/main`"),
        ({"release_is_ancestor": False}, "kein Vorfahre"),
        ({"src_time": "300", "build_time": "200"}, "web/build ist älter"),
        ({"gates_ok": False}, "rot"),
    ],
)
def test_every_refusal_stops_before_anything_changes(root: Path, kw: dict, message: str) -> None:
    repo = FakeRepo(**kw)
    with pytest.raises(rel.ReleaseError, match=message):
        _go(root, repo)
    assert not _pushes(repo)
    assert 'version = "0.4.1-beta"' in (root / "pyproject.toml").read_text(encoding="utf-8")


def test_existing_tag_is_refused(root: Path) -> None:
    repo = FakeRepo(tag_exists="v0.4.2-beta")
    with pytest.raises(rel.ReleaseError, match="existiert schon"):
        _go(root, repo, tag_it=True)


def test_declined_confirmation_changes_nothing(root: Path) -> None:
    repo = FakeRepo()
    with pytest.raises(rel.ReleaseError, match="Abgebrochen"):
        _go(root, repo, answer=False)
    assert not _pushes(repo)
    assert 'version = "0.4.1-beta"' in (root / "pyproject.toml").read_text(encoding="utf-8")


def test_failed_push_says_release_is_unchanged(root: Path) -> None:
    repo = FakeRepo(push_ok=False)
    with pytest.raises(rel.ReleaseError, match="unverändert"):
        _go(root, repo)


def test_real_run_survives_output_that_is_not_utf8() -> None:
    import sys

    out, code = rel._real_run(
        [sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'caf\\xe9 ok')"]
    )
    assert code == 0 and "ok" in out


def _snapshot(root: Path) -> dict[str, bytes]:
    names = ("pyproject.toml", "CHANGELOG.md", "WAS-IST-NEU.md", "README.md",
             "web/package.json", "web/package-lock.json")
    return {n: (root / n).read_bytes() for n in names}


def test_every_place_that_names_the_version_is_bumped_before_the_gates(root: Path) -> None:
    seen_at_gate: dict[str, bytes] = {}

    class Watching(FakeRepo):
        def __call__(self, cmd):
            if cmd[0] != "git" and not seen_at_gate:
                seen_at_gate.update(_snapshot(root))
            return super().__call__(cmd)

    _go(root, Watching())
    for name in ("pyproject.toml", "web/package.json", "README.md"):
        assert b"0.4.2" in seen_at_gate[name], f"{name} was not bumped when the tests ran"
    assert b"0.4.2--beta" in seen_at_gate["README.md"] and b"(v0.4.2)" in seen_at_gate["README.md"]
    assert seen_at_gate["web/package-lock.json"].count(b"0.4.2-beta") == 2
    assert b'"version": "1.0.0"' in seen_at_gate["web/package-lock.json"]


@pytest.mark.parametrize("how", ["gates", "declined", "dry_run"])
def test_every_file_is_restored_when_the_release_does_not_happen(root: Path, how: str) -> None:
    before = _snapshot(root)
    repo = FakeRepo(gates_ok=(how != "gates"))
    with pytest.raises(rel.ReleaseError) if how != "dry_run" else _nothing():
        _go(root, repo, answer=(how != "declined"), dry_run=(how == "dry_run"))
    assert _snapshot(root) == before


def _nothing():
    from contextlib import nullcontext

    return nullcontext()


def test_files_with_windows_line_endings_are_handled(root: Path) -> None:
    for name in ("CHANGELOG.md", "WAS-IST-NEU.md"):
        path = root / name
        path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    _go(root, FakeRepo())
    assert b"## [0.4.2-beta]" in (root / "CHANGELOG.md").read_bytes()


def test_a_place_that_does_not_name_the_current_version_stops_the_release(root: Path) -> None:
    (root / "web" / "package.json").write_text(
        PACKAGE_JSON.replace("0.4.1-beta", "0.3.0-beta"), encoding="utf-8"
    )
    before = _snapshot(root)
    with pytest.raises(rel.ReleaseError, match="uneinheitlich"):
        _go(root, FakeRepo())
    assert _snapshot(root) == before
