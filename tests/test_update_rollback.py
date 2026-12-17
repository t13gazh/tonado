"""The safety net for an update that installs cleanly but cannot start.

Two halves are tested here:

* the app side — does SystemService name the commit to return to, and does it
  withdraw that statement once the new version has served for a while;
* the script side — ``system/rollback.sh`` is run for real against a throwaway
  git repository, so its refusals and its one happy path are measured instead
  of read. Those runs need bash and git and are skipped where either is absent.

What cannot be tested here: that systemd fires ``OnFailure=`` at the moment we
expect. That is a property of the box and belongs in a device test.
"""

import asyncio
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from core.services.system_service import (
    UPDATE_CONFIRM_SECONDS,
    UPDATE_PENDING_FILE,
    SystemService,
)

REPO = Path(__file__).resolve().parent.parent
ROLLBACK_SH = REPO / "system" / "rollback.sh"


# --------------------------------------------------------------------------
# App side
# --------------------------------------------------------------------------


def test_marker_names_the_commit_to_return_to(tmp_path: Path) -> None:
    svc = SystemService(install_dir=tmp_path)
    svc._mark_update_pending("a" * 40)
    assert (tmp_path / UPDATE_PENDING_FILE).read_text(encoding="utf-8") == "a" * 40 + "\n"


def test_marker_failure_never_aborts_the_update(tmp_path: Path) -> None:
    """A box that cannot write the marker still updates — just without the net."""
    missing = tmp_path / "gone"
    svc = SystemService(install_dir=missing)
    svc._mark_update_pending("b" * 40)  # must not raise
    assert not missing.exists()


@pytest.mark.asyncio
async def test_a_version_that_serves_long_enough_withdraws_the_marker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    marker = tmp_path / UPDATE_PENDING_FILE
    marker.write_text("c" * 40 + "\n", encoding="utf-8")
    svc = SystemService(install_dir=tmp_path)

    slept: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        slept.append(seconds)

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    await svc.start()
    assert svc._confirm_task is not None
    await svc._confirm_task

    assert slept == [UPDATE_CONFIRM_SECONDS]
    assert not marker.exists(), "the marker must be gone once the version proved itself"


@pytest.mark.asyncio
async def test_a_version_that_dies_early_leaves_the_marker(tmp_path: Path) -> None:
    """Shutting down inside the grace period must not count as proof."""
    marker = tmp_path / UPDATE_PENDING_FILE
    marker.write_text("d" * 40 + "\n", encoding="utf-8")
    svc = SystemService(install_dir=tmp_path)

    await svc.start()
    await svc.stop()  # cancels the confirmation before the grace period ends

    assert marker.exists(), "an early stop must leave the rollback armed"
    assert svc._confirm_task is None


@pytest.mark.asyncio
async def test_stop_is_safe_without_start(tmp_path: Path) -> None:
    await SystemService(install_dir=tmp_path).stop()


# --------------------------------------------------------------------------
# Script side — run for real
# --------------------------------------------------------------------------

# The script runs under any bash with git — on the box that is the system
# shell, on a Windows workstation the one that ships with git. Both execute
# the same file, so the behaviour below is measured, not assumed.
BASH = shutil.which("bash")
needs_bash = pytest.mark.skipif(
    BASH is None or shutil.which("git") is None,
    reason="rollback.sh needs bash and git",
)


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


@pytest.fixture
def fake_box(tmp_path: Path) -> dict[str, object]:
    """A checkout with two commits and a stand-in for systemctl/runuser/stat.

    rollback.sh hardcodes /opt/tonado and calls systemctl, runuser and stat.
    The shims put those on PATH so the script's own logic — its refusals, the
    reset, the pip decision — is what gets measured, not the system around it.
    """
    repo = tmp_path / "tonado"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "test")
    (repo / "app.py").write_text("old\n", encoding="utf-8")
    (repo / "pyproject.toml").write_text("[project]\nname='t'\n", encoding="utf-8")
    # As on a box: the virtual environment is never tracked. Without this a
    # later `git add -A` would commit it and `git reset --hard` would then
    # delete pip halfway through the rollback.
    (repo / ".gitignore").write_text(".venv/\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "old version")
    old_hash = _git(repo, "rev-parse", "HEAD")
    (repo / "app.py").write_text("new and broken\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "new version")
    new_hash = _git(repo, "rev-parse", "HEAD")

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    calls = tmp_path / "calls.log"
    for name, body in {
        # runuser -u <user> -- <cmd...>: drop the first three arguments and run
        # the rest as the current user.
        "runuser": 'shift 2\n[ "$1" = "--" ] && shift\nexec "$@"\n',
        "systemctl": f'echo "systemctl $*" >> "{calls}"\n',
        "stat": "echo tester\n",
        "id": "echo 0\n",
    }.items():
        f = bin_dir / name
        f.write_text("#!/bin/bash\n" + body, encoding="utf-8")
        f.chmod(0o755)

    script = tmp_path / "rollback.sh"
    script.write_text(
        ROLLBACK_SH.read_text(encoding="utf-8").replace(
            'INSTALL_DIR="/opt/tonado"', f'INSTALL_DIR="{repo}"'
        ),
        encoding="utf-8",
    )
    script.chmod(0o755)

    return {
        "repo": repo,
        "old": old_hash,
        "new": new_hash,
        "script": script,
        "calls": calls,
        # ":" and not os.pathsep: bash splits PATH on a colon even on Windows,
        # so a semicolon would silently hide the stand-ins.
        "env": {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"},
    }


def _run(box: dict[str, object]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [BASH, str(box["script"])],
        capture_output=True,
        text=True,
        env=box["env"],
    )


@needs_bash
def test_without_a_marker_it_only_re_arms_the_service(fake_box) -> None:
    """The failure has another cause — undoing an update would be wrong."""
    result = _run(fake_box)
    repo = fake_box["repo"]

    assert result.returncode == 0, result.stderr
    assert "no pending update" in result.stdout
    assert _git(repo, "rev-parse", "HEAD") == fake_box["new"]
    calls = Path(fake_box["calls"]).read_text(encoding="utf-8")
    assert "reset-failed tonado.service" in calls
    assert "start tonado.service" in calls


@needs_bash
def test_a_pending_update_is_undone(fake_box) -> None:
    repo = fake_box["repo"]
    (repo / ".update-pending").write_text(fake_box["old"] + "\n", encoding="utf-8")

    result = _run(fake_box)

    assert result.returncode == 0, result.stderr
    assert _git(repo, "rev-parse", "HEAD") == fake_box["old"]
    assert (repo / "app.py").read_text(encoding="utf-8") == "old\n"
    assert not (repo / ".update-pending").exists(), "the marker must not survive"
    assert "start tonado.service" in Path(fake_box["calls"]).read_text(encoding="utf-8")


@needs_bash
@pytest.mark.parametrize(
    "content",
    [
        "not-a-hash\n",
        "",
        "../../etc/passwd\n",
        "HEAD\n",
        "a" * 40 + "\n",  # well-formed but unknown here
        "$(touch /tmp/pwned)\n",
    ],
    ids=["garbage", "empty", "path", "revision", "unknown-commit", "injection"],
)
def test_untrusted_marker_content_is_refused(fake_box, content: str) -> None:
    """The marker sits in a directory the service user owns — it is input."""
    repo = fake_box["repo"]
    (repo / ".update-pending").write_text(content, encoding="utf-8")

    result = _run(fake_box)

    assert result.returncode == 0, result.stderr
    assert _git(repo, "rev-parse", "HEAD") == fake_box["new"], "checkout was moved"
    assert not (repo / ".update-pending").exists()
    assert "refusing" in result.stdout or "unknown" in result.stdout


@needs_bash
def test_a_newer_commit_is_refused(fake_box) -> None:
    """Only ever backwards: the marker must not pull in another version."""
    repo = fake_box["repo"]
    _git(repo, "checkout", "-q", "-b", "side", fake_box["old"])
    (repo / "app.py").write_text("sideways\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "a commit that is no ancestor")
    side = _git(repo, "rev-parse", "HEAD")
    _git(repo, "checkout", "-q", "main")
    (repo / ".update-pending").write_text(side + "\n", encoding="utf-8")

    result = _run(fake_box)

    assert "not an ancestor" in result.stdout
    assert _git(repo, "rev-parse", "HEAD") == fake_box["new"]


@needs_bash
def test_pip_runs_only_when_dependencies_changed(fake_box) -> None:
    """Reinstalling takes minutes on a Pi — it must happen only when needed.

    Asserted on the script's own statement rather than on a pip stand-in being
    executed: a file's executable bit cannot be set from Python on Windows, so
    a stand-in would measure the workstation, not the decision. That the call
    itself works was checked by hand against a throwaway checkout.
    """
    repo = fake_box["repo"]
    (repo / ".venv" / "bin").mkdir(parents=True)
    (repo / ".venv" / "bin" / "pip").write_text("#!/bin/bash\n", encoding="utf-8")

    # pyproject is identical in both commits -> no reinstall.
    (repo / ".update-pending").write_text(fake_box["old"] + "\n", encoding="utf-8")
    first = _run(fake_box)
    assert "reinstalling" not in first.stdout, (
        f"dependencies did not change, yet: {first.stdout}"
    )

    # Now a commit that does change it.
    (repo / "pyproject.toml").write_text(
        "[project]\nname='t'\ndependencies=['x']\n", encoding="utf-8"
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "change dependencies")
    (repo / ".update-pending").write_text(fake_box["old"] + "\n", encoding="utf-8")
    second = _run(fake_box)
    assert "reinstalling" in second.stdout, (
        f"dependencies changed but were not reinstalled: {second.stdout}"
    )


# --------------------------------------------------------------------------
# Wiring — the parts that go missing when someone adds a file and forgets a list
# --------------------------------------------------------------------------


def test_the_unit_hands_over_to_the_rollback() -> None:
    unit = (REPO / "system" / "tonado.service").read_text(encoding="utf-8")
    assert "OnFailure=tonado-rollback.service" in unit
    assert "StartLimitIntervalSec=300" in unit
    assert "StartLimitBurst=5" in unit


def test_both_install_paths_write_the_same_unit_keys() -> None:
    """install.sh writes tonado.service from a heredoc of its own.

    Two sources for one unit drift apart silently, and the one that drifts is
    the one nobody looks at. These keys decide whether the rollback exists at
    all, so they are compared.
    """
    repo_unit = (REPO / "system" / "tonado.service").read_text(encoding="utf-8")
    installer = (REPO / "system" / "install.sh").read_text(encoding="utf-8")
    for key in (
        "StartLimitIntervalSec=300",
        "StartLimitBurst=5",
        "OnFailure=tonado-rollback.service",
    ):
        assert key in repo_unit
        assert key in installer, f"install.sh never writes {key}"


def test_the_rollback_unit_is_never_enabled() -> None:
    """Only OnFailure= may start it; an [Install] section would run it at boot."""
    unit = (REPO / "system" / "tonado-rollback.service").read_text(encoding="utf-8")
    sections = [line.strip() for line in unit.splitlines() if line.startswith("[")]
    assert "[Install]" not in sections, sections
    assert "ExecStart=/usr/local/lib/tonado/rollback.sh" in unit

    finalize = (
        REPO
        / "scripts"
        / "pi-gen-stage"
        / "stage-tonado"
        / "04-tonado-finalize"
        / "00-run.sh"
    ).read_text(encoding="utf-8")
    assert "systemctl enable tonado-rollback.service" not in finalize
    installer = (REPO / "system" / "install.sh").read_text(encoding="utf-8")
    assert "systemctl enable tonado-rollback.service" not in installer


def test_the_script_refuses_arguments() -> None:
    """Fixed argv, like every other root helper."""
    script = ROLLBACK_SH.read_text(encoding="utf-8")
    assert 'if [ "$#" -ne 0 ]; then' in script
    # It must never run git as root in a directory the service user owns.
    assert "runuser -u" in script


# --------------------------------------------------------------------------
# What the review of 2026-12-17 found: the net must not fail on its own errors
# --------------------------------------------------------------------------


@needs_bash
def test_an_oversized_marker_still_restarts_the_service(fake_box) -> None:
    """The marker is written by the service user, so its size is input too.

    Measured before the fix: a pipe into `head -c` died of SIGPIPE with exit
    141 and not one systemctl call — the box stayed dead, which is the single
    state this feature exists to prevent.
    """
    repo = fake_box["repo"]
    (repo / ".update-pending").write_text("a" * 2_000_000, encoding="utf-8")

    result = _run(fake_box)

    assert result.returncode == 0, f"rc={result.returncode}: {result.stderr}"
    calls = Path(fake_box["calls"]).read_text(encoding="utf-8")
    assert "start tonado.service" in calls, "box left dead by an oversized marker"


@needs_bash
def test_the_service_restarts_even_when_the_script_itself_fails(
    fake_box, tmp_path: Path
) -> None:
    """Any unexpected non-zero under `set -e` used to skip the restart.

    Stand-in for the class: whatever breaks — an unreadable checkout, a damaged
    git index — the box must still be told to come back up.
    """
    broken_stat = tmp_path / "bin" / "stat"
    broken_stat.write_text("#!/bin/bash\nexit 1\n", encoding="utf-8")
    repo = fake_box["repo"]
    (repo / ".update-pending").write_text(fake_box["old"] + "\n", encoding="utf-8")

    _run(fake_box)

    calls = Path(fake_box["calls"]).read_text(encoding="utf-8")
    assert "start tonado.service" in calls, "box left dead by a failing helper"


@pytest.mark.asyncio
async def test_writing_a_marker_re_arms_the_confirmation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An update whose restart never happens must withdraw its own marker.

    The restart is fire-and-forget and its result is never read. On a mock box
    it does not happen at all. Without re-arming, the marker would stay and the
    next start-limit hit — for any reason — would roll back a healthy box.
    """
    async def no_wait(seconds: float) -> None:
        return None

    monkeypatch.setattr(asyncio, "sleep", no_wait)
    svc = SystemService(install_dir=tmp_path)
    await svc.start()
    first = svc._confirm_task
    assert first is not None
    await first  # the grace period of this process is over

    svc._mark_update_pending("e" * 40)
    assert svc._confirm_task is not first, "the clock was not re-armed"
    assert svc._confirm_task is not None
    await svc._confirm_task
    assert not (tmp_path / UPDATE_PENDING_FILE).exists()
