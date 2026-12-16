"""Tests for the system/update service — K5 hardening."""

import asyncio
import logging
import re
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from core.services.system_service import (
    UPDATE_ALREADY_RUNNING_ERROR,
    UPDATE_BRANCH,
    UPDATE_CHANNEL_ERROR,
    SystemService,
    notes_between,
    parse_version,
    version_key,
)


@pytest.fixture
def install_dir(tmp_path: Path) -> Path:
    """Create a fake install directory that looks like a git checkout."""
    install = tmp_path / "tonado"
    (install / ".git").mkdir(parents=True)
    return install


@pytest.fixture
def svc(install_dir: Path) -> SystemService:
    service = SystemService(install_dir=install_dir)
    # Neutralise the restart() call — we don't want to reboot the test runner
    service.restart = AsyncMock(return_value=None)
    return service


def _queue(*results):
    """AsyncMock whose side_effect pops tuples from a queue."""
    mock = AsyncMock()
    mock.side_effect = list(results)
    return mock


@pytest.mark.asyncio
async def test_check_update_no_git(tmp_path: Path) -> None:
    s = SystemService(install_dir=tmp_path / "nope")
    result = await s.check_update()
    assert result["available"] is False
    assert "Git" in result["error"]


@pytest.mark.asyncio
async def test_apply_update_no_git(tmp_path: Path) -> None:
    s = SystemService(install_dir=tmp_path / "nope")
    result = await s.apply_update()
    assert result["success"] is False


@pytest.mark.asyncio
async def test_apply_update_happy_path_no_pyproject_change(svc: SystemService) -> None:
    """Happy path: git fetch/pull succeeds, pyproject untouched → no pip reinstall."""
    calls: list[tuple] = []
    revparse_count = 0

    async def fake_async_run(cmd, timeout=None):
        nonlocal revparse_count
        calls.append(tuple(cmd))
        # cmd shape: ["git", "-C", <install_dir>, <op>, ...]
        if cmd[:2] == ["git", "-C"]:
            op = cmd[3]
            # rev-parse HEAD is called twice: once before pull, once after.
            # Return distinct hashes so the "no changes" shortcut is not taken.
            if op == "rev-parse":
                revparse_count += 1
                return 0, ("abc123\n" if revparse_count == 1 else "def456\n"), ""
            if op == "reset":
                return 0, "", ""
            if op == "clean":
                return 0, "", ""
            if op == "pull":
                return 0, "Updating\n", ""
            if op == "diff":
                # No pyproject.toml changed
                return 0, "README.md\nweb/build/app.js\n", ""
        return 0, "", ""

    with patch("core.services.system_service.async_run", side_effect=fake_async_run):
        result = await svc.apply_update()

    assert result["success"] is True
    assert result["new_commit_hash"] == "def456"
    svc.restart.assert_awaited_once()
    # Verify no pip install call happened
    assert not any("pip" in " ".join(c) for c in calls)


@pytest.mark.asyncio
async def test_apply_update_pull_names_remote_and_branch_and_hides_git_text(
    svc: SystemService,
) -> None:
    """Images clone a tag (no branch), so a bare `git pull` fails there; the
    parent must see a plain sentence, never git's own text."""
    pulls: list[tuple] = []

    async def fake_async_run(cmd, timeout=None):
        if cmd[:2] == ["git", "-C"]:
            op = cmd[3]
            if op == "rev-parse":
                return 0, "abc123\n", ""
            if op == "pull":
                pulls.append(tuple(cmd[3:]))
                return 1, "", "You are not currently on a branch."
        return 0, "", ""

    with patch("core.services.system_service.async_run", side_effect=fake_async_run):
        result = await svc.apply_update()

    assert pulls == [("pull", "--ff-only", "origin", UPDATE_BRANCH)]
    assert result["success"] is False
    assert "branch" not in result["error"]
    assert "Internet" in result["error"]


@pytest.mark.asyncio
async def test_apply_update_pip_fails_triggers_rollback_with_reinstall(
    svc: SystemService, install_dir: Path
) -> None:
    """When pyproject.toml changed and pip fails, rollback must git-reset AND reinstall deps."""
    # Pretend there's a venv pip so the rollback tries to reinstall
    venv_pip = install_dir / ".venv" / "bin" / "pip"
    venv_pip.parent.mkdir(parents=True)
    venv_pip.touch()

    reset_to_rollback = False
    pip_call_count = 0
    revparse_count = 0

    async def fake_async_run(cmd, timeout=None):
        nonlocal reset_to_rollback, pip_call_count, revparse_count
        if cmd[:2] == ["git", "-C"]:
            op = cmd[3]
            if op == "rev-parse":
                # First call (pre-pull): old hash; second (post-pull): new hash
                revparse_count += 1
                return 0, ("oldcommit\n" if revparse_count == 1 else "newcommit\n"), ""
            if op == "reset" and cmd[-1] == "oldcommit":
                reset_to_rollback = True
                return 0, "", ""
            if op == "reset":
                return 0, "", ""
            if op == "clean":
                return 0, "", ""
            if op == "pull":
                return 0, "Fast-forward", ""
            if op == "diff":
                return 0, "pyproject.toml\n", ""  # triggers pip
        if "pip" in cmd[0]:
            pip_call_count += 1
            # First call (forward install) fails; second (rollback reinstall) succeeds
            return (1 if pip_call_count == 1 else 0), "", "ERROR: dep conflict"
        return 0, "", ""

    with patch("core.services.system_service.async_run", side_effect=fake_async_run):
        result = await svc.apply_update()

    assert result["success"] is False
    assert "Rollback" in result["error"]
    assert reset_to_rollback, "rollback must run git reset --hard <oldcommit>"
    assert pip_call_count == 2, "rollback must reinstall deps with the old pyproject"
    # restart was never reached
    svc.restart.assert_not_awaited()


@pytest.mark.asyncio
async def test_apply_update_exception_rollback_does_not_reinstall(
    svc: SystemService, install_dir: Path
) -> None:
    """If pull itself raises, pip step hasn't run — rollback must NOT reinstall deps."""
    venv_pip = install_dir / ".venv" / "bin" / "pip"
    venv_pip.parent.mkdir(parents=True)
    venv_pip.touch()

    pip_calls = 0
    reset_calls = 0

    async def fake_async_run(cmd, timeout=None):
        nonlocal pip_calls, reset_calls
        if cmd[:2] == ["git", "-C"]:
            op = cmd[3]
            if op == "rev-parse":
                return 0, "oldcommit\n", ""
            if op == "pull":
                raise RuntimeError("network down")
            if op == "reset":
                reset_calls += 1
                return 0, "", ""
            return 0, "", ""
        if "pip" in cmd[0]:
            pip_calls += 1
            return 0, "", ""
        return 0, "", ""

    with patch("core.services.system_service.async_run", side_effect=fake_async_run):
        result = await svc.apply_update()

    assert result["success"] is False
    assert reset_calls >= 1  # at least the rollback reset
    assert pip_calls == 0, "pip must not run during pre-pip rollback"


@pytest.mark.asyncio
async def test_concurrent_apply_second_call_is_refused(svc: SystemService) -> None:
    """A second apply while one runs is refused at once and never touches git."""
    concurrent = 0
    peak = 0
    # Toggle old/new hashes per apply_update invocation (pre/post pull).
    # Keeping them equal inside a single call would take the "no changes"
    # shortcut and skip the diff path we want to exercise here.
    revparse_seq = iter(["a\n", "b\n", "c\n", "d\n"])

    async def fake_async_run(cmd, timeout=None):
        nonlocal concurrent, peak
        concurrent += 1
        peak = max(peak, concurrent)
        await asyncio.sleep(0.02)  # simulate work
        concurrent -= 1
        if cmd[:2] == ["git", "-C"]:
            op = cmd[3]
            if op == "rev-parse":
                return 0, next(revparse_seq), ""
            if op == "diff":
                return 0, "", ""
        return 0, "", ""

    with patch("core.services.system_service.async_run", side_effect=fake_async_run):
        results = await asyncio.gather(svc.apply_update(), svc.apply_update())

    assert results[0]["success"] is True
    assert results[1] == {
        "success": False,
        "already_running": True,
        "error": UPDATE_ALREADY_RUNNING_ERROR,
    }
    assert peak == 1, f"update calls must be serialised, saw {peak} concurrent subprocesses"


@pytest.mark.asyncio
async def test_apply_allowed_again_after_failure(svc: SystemService) -> None:
    """A failed apply must not leave the 'already running' flag set."""
    with patch(
        "core.services.system_service.async_run",
        side_effect=RuntimeError("boom"),
    ):
        with pytest.raises(RuntimeError):
            await svc.apply_update()
    assert svc._applying is False


@pytest.mark.asyncio
async def test_check_update_waits_for_apply(svc: SystemService) -> None:
    """check_update takes the same lock as apply_update."""
    apply_started = asyncio.Event()
    apply_may_finish = asyncio.Event()
    order: list[str] = []
    revparse_count = 0

    async def fake_async_run(cmd, timeout=None):
        nonlocal revparse_count
        if cmd[:2] == ["git", "-C"]:
            op = cmd[3]
            if op == "fetch":
                order.append("check-fetch")
                return 0, "", ""
            if op == "rev-parse":
                revparse_count += 1
                if revparse_count == 1:
                    order.append("apply-revparse")
                    apply_started.set()
                    await apply_may_finish.wait()
                    return 0, "abc\n", ""
                # Post-pull rev-parse: return a different hash so the
                # apply path continues past the "no changes" shortcut.
                return 0, "def\n", ""
            if op == "show":
                return 0, 'version = "1.2.3"\n', ""
            if op == "log":
                return 0, "", ""
            if op == "diff":
                return 0, "", ""
        return 0, "", ""

    with patch("core.services.system_service.async_run", side_effect=fake_async_run):
        apply_task = asyncio.create_task(svc.apply_update())
        await apply_started.wait()
        # check_update started while apply holds the lock — must not fetch yet
        check_task = asyncio.create_task(svc.check_update())
        await asyncio.sleep(0.05)
        assert "check-fetch" not in order
        apply_may_finish.set()
        await asyncio.gather(apply_task, check_task)

    assert order.index("apply-revparse") < order.index("check-fetch")


@pytest.mark.asyncio
async def test_apply_update_pip_timeout_rolls_back(
    svc: SystemService, install_dir: Path
) -> None:
    """pip returning a timeout-failure (rc=1) triggers rollback to old hash."""
    venv_pip = install_dir / ".venv" / "bin" / "pip"
    venv_pip.parent.mkdir(parents=True)
    venv_pip.touch()

    reset_to_rollback = False
    pip_timeout_seen = False
    revparse_count = 0

    async def fake_async_run(cmd, timeout=None):
        nonlocal reset_to_rollback, pip_timeout_seen, revparse_count
        if cmd[:2] == ["git", "-C"]:
            op = cmd[3]
            if op == "rev-parse":
                revparse_count += 1
                return 0, ("oldcommit\n" if revparse_count == 1 else "newcommit\n"), ""
            if op == "reset" and cmd[-1] == "oldcommit":
                reset_to_rollback = True
                return 0, "", ""
            if op == "reset":
                return 0, "", ""
            if op == "clean":
                return 0, "", ""
            if op == "pull":
                return 0, "Fast-forward", ""
            if op == "diff":
                return 0, "pyproject.toml\n", ""  # triggers pip
        if "pip" in cmd[0]:
            # Simulate the timeout path: async_run maps TimeoutError to
            # (1, "", "Command timed out after ...s"). Rollback pip
            # (second call) is allowed to succeed.
            if not pip_timeout_seen:
                pip_timeout_seen = True
                # Assert the caller passed a generous timeout
                assert timeout is not None and timeout >= 300, (
                    f"pip install must use a generous timeout, got {timeout}"
                )
                return 1, "", "Command timed out after 600s"
            return 0, "", ""
        return 0, "", ""

    with patch("core.services.system_service.async_run", side_effect=fake_async_run):
        result = await svc.apply_update()

    assert result["success"] is False
    assert "Rollback" in result["error"]
    assert pip_timeout_seen, "pip install must have been attempted"
    assert reset_to_rollback, "rollback must run git reset --hard <oldcommit>"
    svc.restart.assert_not_awaited()


@pytest.mark.asyncio
async def test_apply_update_already_up_to_date(svc: SystemService) -> None:
    """HEAD unchanged after pull → success, no_changes=True, no restart, no pip."""
    calls: list[tuple] = []

    async def fake_async_run(cmd, timeout=None):
        calls.append(tuple(cmd))
        if cmd[:2] == ["git", "-C"]:
            op = cmd[3]
            if op == "rev-parse":
                # Both pre- and post-pull return the same hash
                return 0, "samehash\n", ""
            if op == "reset":
                return 0, "", ""
            if op == "clean":
                return 0, "", ""
            if op == "pull":
                return 0, "Already up to date.\n", ""
            if op == "diff":
                return 0, "", ""
        return 0, "", ""

    with patch("core.services.system_service.async_run", side_effect=fake_async_run):
        result = await svc.apply_update()

    assert result["success"] is True
    assert result["no_changes"] is True
    assert result["files_changed"] == 0
    assert result["new_commit_hash"] == "samehash"
    svc.restart.assert_not_awaited()
    # Neither pip nor `git diff` need to run when HEAD didn't move
    assert not any("pip" in " ".join(c) for c in calls)
    assert not any(c[:2] == ("git", "-C") and c[3] == "diff" for c in calls)


@pytest.mark.asyncio
async def test_apply_update_reset_fails_aborts_early(svc: SystemService) -> None:
    """If the pre-pull `git reset --hard HEAD` fails, abort before pulling."""
    saw_pull = False

    async def fake_async_run(cmd, timeout=None):
        nonlocal saw_pull
        if cmd[:2] == ["git", "-C"]:
            op = cmd[3]
            if op == "rev-parse":
                return 0, "oldcommit\n", ""
            if op == "reset":
                # reset --hard HEAD — fails hard
                return 1, "", "fatal: unable to unlink 'web/build/app.js'"
            if op == "pull":
                saw_pull = True
                return 0, "", ""
        return 0, "", ""

    with patch("core.services.system_service.async_run", side_effect=fake_async_run):
        result = await svc.apply_update()

    assert result["success"] is False
    assert "Reset" in result["error"]
    assert not saw_pull, "pull must not run after reset failure"
    svc.restart.assert_not_awaited()


@pytest.mark.asyncio
async def test_rollback_git_reset_failure_is_logged(
    svc: SystemService, install_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """When rollback's `git reset --hard <hash>` fails, log hash + rc + stderr."""
    venv_pip = install_dir / ".venv" / "bin" / "pip"
    venv_pip.parent.mkdir(parents=True)
    venv_pip.touch()

    revparse_count = 0

    async def fake_async_run(cmd, timeout=None):
        nonlocal revparse_count
        if cmd[:2] == ["git", "-C"]:
            op = cmd[3]
            if op == "rev-parse":
                revparse_count += 1
                return 0, ("oldcommit\n" if revparse_count == 1 else "newcommit\n"), ""
            if op == "reset":
                if cmd[-1] == "oldcommit":
                    # Rollback reset: fail
                    return 1, "", "fatal: reference broken"
                # Pre-pull reset: succeed
                return 0, "", ""
            if op == "clean":
                return 0, "", ""
            if op == "pull":
                return 0, "Fast-forward", ""
            if op == "diff":
                return 0, "pyproject.toml\n", ""
        if "pip" in cmd[0]:
            # Trigger the rollback path by failing the forward pip install
            return 1, "", "dep conflict"
        return 0, "", ""

    with caplog.at_level(logging.ERROR, logger="core.services.system_service"):
        with patch(
            "core.services.system_service.async_run", side_effect=fake_async_run
        ):
            result = await svc.apply_update()

    assert result["success"] is False
    # Expect a rollback-reset error record that mentions hash, rc, and stderr
    rollback_records = [
        r for r in caplog.records if "Rollback" in r.getMessage()
    ]
    assert rollback_records, "rollback reset failure must be logged"
    msg = next(
        (r.getMessage() for r in rollback_records if "git reset" in r.getMessage()),
        "",
    )
    assert "oldcommit" in msg, f"rollback log must include hash, got: {msg!r}"
    assert "rc=1" in msg, f"rollback log must include rc, got: {msg!r}"
    assert "reference broken" in msg, f"rollback log must include stderr, got: {msg!r}"


# --- Saving before a halt -------------------------------------------------
#
# Every way of switching the box off has to persist the resume position:
# the empty battery, the button on the board, the idle timeout and the button
# in the app. The app's own button used to skip it, because only the battery
# service called a save of its own. The hook therefore belongs to the service
# that performs the halt.


@pytest.mark.asyncio
async def test_shutdown_saves_state_first(svc: SystemService) -> None:
    order: list[str] = []
    svc._is_pi = True
    svc._may_run = AsyncMock(return_value=True)
    svc.before_shutdown = AsyncMock(side_effect=lambda: order.append("save"))
    svc.before_poweroff = AsyncMock(side_effect=lambda: order.append("arm"))
    svc._fire_and_forget = lambda *cmd, **kw: order.append("halt")

    await svc.shutdown()

    assert order == ["save", "arm", "halt"]


@pytest.mark.asyncio
async def test_shutdown_saves_even_without_a_board(svc: SystemService) -> None:
    svc._is_pi = True
    svc._may_run = AsyncMock(return_value=True)
    svc.before_shutdown = AsyncMock()
    svc._fire_and_forget = lambda *cmd, **kw: None

    await svc.shutdown()

    svc.before_shutdown.assert_awaited_once()


@pytest.mark.asyncio
async def test_failed_save_does_not_block_the_halt(
    svc: SystemService, caplog: pytest.LogCaptureFixture
) -> None:
    """On battery, a refused halt would mean running until the cell is flat."""
    halted: list[str] = []
    svc._is_pi = True
    svc._may_run = AsyncMock(return_value=True)
    svc.before_shutdown = AsyncMock(side_effect=RuntimeError("database locked"))
    svc._fire_and_forget = lambda *cmd, **kw: halted.append(" ".join(cmd))

    with caplog.at_level(logging.ERROR, logger="core.services.system_service"):
        await svc.shutdown()

    assert halted == ["sudo shutdown -h now"]
    assert any("before shutdown failed" in r.getMessage() for r in caplog.records)


@pytest.mark.asyncio
async def test_shutdown_without_a_save_hook_is_fine(svc: SystemService) -> None:
    svc._is_pi = False
    await svc.shutdown()  # must not raise


# --- Update channel: the `release` branch -----------------------------------


def test_update_branch_matches_the_root_helper() -> None:
    """The app and the root-side helper must name the same branch."""
    script = Path(__file__).resolve().parent.parent / "system" / "update-system.sh"
    ref = re.search(r'^REF="([^"]+)"', script.read_text(encoding="utf-8"), re.M)
    assert ref is not None
    assert ref.group(1) == UPDATE_BRANCH == "release"


def test_parse_version_reads_the_project_table_only() -> None:
    text = '[tool.x]\nversion_file = "a"\nversion = "9"\n[project]\nversion = "0.4.3-beta"\n'
    assert parse_version(text) == "0.4.3-beta"
    assert parse_version("not toml [") is None
    assert parse_version('[project]\nname = "x"\n') is None


def _check_runner(*, fetch_rc: int = 0, commits: str = "abc1 one\n", notes: str = ""):
    """async_run fake for check_update; records the git operations it sees."""
    seen: list[tuple] = []

    async def fake_async_run(cmd, timeout=None):
        seen.append(tuple(cmd[3:]))
        op = cmd[3]
        if op == "fetch":
            return fetch_rc, "", "fatal: couldn't find remote ref" if fetch_rc else ""
        if op == "show":
            if cmd[4].endswith("pyproject.toml"):
                return 0, '[project]\nversion = "0.4.2"\n', ""
            return 0, notes, ""
        if op == "log":
            return 0, commits, ""
        return 0, "", ""

    return fake_async_run, seen


@pytest.mark.asyncio
async def test_check_update_fetches_only_the_update_branch(svc: SystemService) -> None:
    run, seen = _check_runner()
    with patch("core.services.system_service.async_run", side_effect=run):
        result = await svc.check_update()
    assert result["available"] is True
    assert result["remote_version"] == "0.4.2"
    assert (
        "fetch", "--quiet", "origin",
        f"+refs/heads/{UPDATE_BRANCH}:refs/remotes/origin/{UPDATE_BRANCH}",
    ) in seen
    assert ("log", f"HEAD..origin/{UPDATE_BRANCH}", "--oneline") in seen
    assert all("origin/main" not in " ".join(op) for op in seen)


@pytest.mark.asyncio
async def test_check_update_missing_channel_is_an_error_not_up_to_date(
    svc: SystemService,
) -> None:
    run, _ = _check_runner(fetch_rc=128)
    with patch("core.services.system_service.async_run", side_effect=run):
        result = await svc.check_update()
    assert result["available"] is False
    assert result["error"] == UPDATE_CHANNEL_ERROR


@pytest.mark.asyncio
async def test_check_update_notes_need_the_exact_version(svc: SystemService) -> None:
    notes = (
        "## [0.4.20] — 2026-01-01\n### Falsch\n- nope\n"
        "## [0.4.2] — 2026-01-02\n### Richtig\n- yes\n"
        "## [0.4.1] — 2026-01-03\n- old\n"
    )
    run, _ = _check_runner(notes=notes)
    with (
        patch("core.services.system_service.VERSION", "0.4.1"),
        patch("core.services.system_service.async_run", side_effect=run),
    ):
        result = await svc.check_update()
    assert "Richtig" in result["changelog"]
    assert "Falsch" not in result["changelog"]
    assert "old" not in result["changelog"]
    assert result["improvements"] == 1
    assert "commits" not in result  # a commit count means nothing to a parent


@pytest.mark.asyncio
async def test_check_update_without_notes_does_not_count_commits(svc: SystemService) -> None:
    run, _ = _check_runner(commits="a1 one\nb2 two\nc3 three\n", notes="")
    with patch("core.services.system_service.async_run", side_effect=run):
        result = await svc.check_update()
    assert result["available"] is True
    assert result["improvements"] == 0  # three commits are not three improvements
    assert "### Änderungen" in result["changelog"]


_NOTES = """# Was ist neu

## [Unreleased]

### Was du sonst merkst

- noch nicht ausgeliefert

## [0.4.5-beta] — 2026-12-15

### Was du sonst merkst

- Kippen wird wieder erkannt.

## [0.4.4-beta] — 2026-12-15

### Was du sonst merkst

- Die Box startet still.
- Kalibrierung klappt schräg.

## [0.4.3-beta] — 2026-12-14

### Wichtig: bitte das Passwort erneuern

- Einstellungen öffnen.
- System öffnen.

### Was du sonst merkst

- Systemseite öffnet sich sofort.

## [0.4.2-beta] — 2026-12-13

### Was du sonst merkst

- schon installiert
"""


def test_notes_between_collects_every_version_in_range() -> None:
    text, improvements = notes_between(_NOTES, "0.4.2-beta", "0.4.5-beta")
    assert "noch nicht ausgeliefert" not in text  # Unreleased
    assert "schon installiert" not in text  # the installed version itself
    for wanted in ("Kippen wird", "Die Box startet still", "Systemseite öffnet"):
        assert wanted in text
    # The same heading of several versions is one block, not three.
    assert text.count("### Was du sonst merkst") == 1
    # 1 + 2 + 1 improvements; the two steps under "Wichtig" are not improvements.
    assert improvements == 4
    assert "Einstellungen öffnen" in text  # but they are still shown


def test_notes_between_single_step_and_nothing_new() -> None:
    _, one = notes_between(_NOTES, "0.4.4-beta", "0.4.5-beta")
    assert one == 1
    assert notes_between(_NOTES, "0.4.5-beta", "0.4.5-beta") == ("", 0)


def test_notes_between_ignores_unparsable_versions() -> None:
    assert notes_between(_NOTES, "dev", "0.4.5-beta") == ("", 0)


def test_version_key_orders_prereleases_and_numbers() -> None:
    order = [
        "0.4.9-alpha", "0.4.9-beta", "0.4.9-rc1", "0.4.9-rc2",
        "0.4.9", "0.4.10-beta", "0.5.0-alpha",
    ]
    keys = [version_key(v) for v in order]
    assert keys == sorted(keys)
    assert version_key("0.4.20") > version_key("0.4.2")
    assert version_key("not-a-version") is None
