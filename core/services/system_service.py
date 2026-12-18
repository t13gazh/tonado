"""System management service.

Provides system info, restart/shutdown, updates, OverlayFS control,
and watchdog configuration.
"""

import asyncio
import contextlib
import logging
import platform
import re
import shutil
import tomllib
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from core.services.base import BaseService
from core.utils.subprocess import async_run

logger = logging.getLogger(__name__)


def parse_version(pyproject_text: str) -> str | None:
    """The ``[project] version`` of a pyproject.toml text, or None."""
    try:
        version = tomllib.loads(pyproject_text)["project"]["version"]
    except (tomllib.TOMLDecodeError, KeyError, TypeError):
        return None
    return version if isinstance(version, str) else None


_VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta|rc\d*))?$")
_PRE_RANK = {"alpha": 0, "beta": 1}


def version_key(version: str) -> tuple | None:
    """Sort key for ``X.Y.Z[-alpha|-beta|-rcN]``; a final release sorts last."""
    m = _VERSION_RE.match(version)
    if not m:
        return None
    pre = m.group(4)
    if pre is None:
        rank: tuple = (3, 0)
    elif pre.startswith("rc"):
        rank = (2, int(pre[2:] or 0))
    else:
        rank = (_PRE_RANK[pre], 0)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), rank)


def notes_between(markdown: str, current: str, remote: str) -> tuple[str, int]:
    """Release notes of every version newer than ``current`` up to ``remote``.

    Returns the merged text (same ``###`` headings of several versions are
    joined, newest first) and the number of improvements: the bullets outside
    "Wichtig" sections, whose bullets are steps to follow, not changes.
    """
    low, high = version_key(current), version_key(remote)
    if low is None or high is None:
        return "", 0
    groups: dict[str, list[str]] = {}
    in_range = False
    heading = ""
    for line in markdown.splitlines():
        header = re.match(r"^## \[([^\]]+)\]", line)
        if header:
            key = version_key(header.group(1))
            in_range = key is not None and low < key <= high
            heading = ""
            continue
        if not in_range or (line.startswith("[") and "]: http" in line):
            continue
        if line.startswith("### "):
            heading = line[4:].strip()
            groups.setdefault(heading, [])
        elif line.strip():
            groups.setdefault(heading, []).append(line.rstrip())
    out: list[str] = []
    improvements = 0
    for name, lines in groups.items():
        if not lines:
            continue
        if name:
            out.append(f"### {name}")
        out.extend(lines)
        if not name.startswith("Wichtig"):
            improvements += sum(1 for ln in lines if ln.startswith("- "))
    return "\n".join(out), improvements


def _read_version() -> str:
    """Read version from pyproject.toml (avoids import dependency)."""
    pyproject = Path(__file__).resolve().parent.parent.parent / "pyproject.toml"
    try:
        return parse_version(pyproject.read_text(encoding="utf-8")) or "0.0.0"
    except OSError:
        return "0.0.0"


VERSION = _read_version()

# Root-owned helper that re-installs the files root executes (the four
# sudoers/unit helper scripts and the four systemd units) from its own clone
# of the remote. It lives outside the checkout on purpose: the checkout
# belongs to the service user, so nothing root runs may be read from there.
SYSTEM_UPDATE_SCRIPT = "/usr/local/lib/tonado/update-system.sh"

# The branch boxes update from. `main` is the working state and never reaches
# a box; `release` only moves forward, via tools/release.py. The root helper
# system/update-system.sh names the same branch (a test keeps them equal).
UPDATE_BRANCH = "release"

# Marker inside the checkout naming the commit that ran before an update. It
# is written just before the restart and removed once the new version has
# served for UPDATE_CONFIRM_SECONDS. tonado-rollback.service reads it when
# systemd gives up restarting the service and puts that commit back — the
# answer to "the update installed fine but the box never came up again".
UPDATE_PENDING_FILE = ".update-pending"

# How long a fresh version has to stay up before it counts as working. Long
# enough to cover start-up on a Pi 3B (~20 s) with room to spare, and short
# enough that it is reached before the systemd start limit window (300 s)
# could expire — otherwise a version that dies a minute in would both mark
# itself good and keep crashing.
UPDATE_CONFIRM_SECONDS = 120.0

# systemd stops Tonado ~1.5 s after the halt command, taking the blinking LED
# with it. The command is scheduled (not awaited) this long after the call,
# so HTTP answers and callers are not held up.
HALT_BLINK_SECONDS = 3.0

UPDATE_CHANNEL_ERROR = (
    "Die Box findet gerade keine Updates. Bitte versuche es später noch einmal."
)

UPDATE_ALREADY_RUNNING_ERROR = (
    "Ein Update läuft bereits, vielleicht von einem anderen Gerät aus. "
    "Warte kurz, die Box startet danach von selbst neu."
)

UPDATE_DOWNLOAD_ERROR = (
    "Das Update konnte nicht geladen werden. Bitte prüfe, ob die Box mit "
    "dem Internet verbunden ist, und versuche es noch einmal."
)


@dataclass
class SystemInfo:
    """System information snapshot."""

    hostname: str = ""
    pi_model: str = ""
    os_version: str = ""
    python_version: str = ""
    tonado_version: str = VERSION
    uptime_seconds: float = 0
    cpu_temp: float = 0
    ram_total_mb: int = 0
    ram_used_mb: int = 0
    disk_total_gb: float = 0
    disk_used_gb: float = 0
    overlay_active: bool = False
    ip_address: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["disk_total_gb"] = round(self.disk_total_gb, 1)
        d["disk_used_gb"] = round(self.disk_used_gb, 1)
        return d


class SystemService(BaseService):
    """System management operations."""

    def __init__(self, install_dir: Path = Path("/opt/tonado")) -> None:
        super().__init__()
        self._install_dir = install_dir
        self._is_pi = Path("/proc/cpuinfo").exists()
        # Serialises update/check against update/apply so `git fetch` and
        # `git pull` don't stomp on each other when two admins click at once.
        self._update_lock = asyncio.Lock()
        # True while an apply runs. check_update shares the lock, so
        # `locked()` alone cannot tell a running apply from a running check.
        self._applying = False
        # Runs once per start: clears the pending-update marker after the
        # grace period, which is what tells the rollback helper that this
        # version works.
        self._confirm_task: asyncio.Task | None = None
        # Set by the battery service: its board has to switch itself off.
        self.before_poweroff: Callable[[], Awaitable[None]] | None = None
        # Set in main: persist what a halt would otherwise lose, above all the
        # resume position of the story that is playing. This hook lives here
        # rather than at each trigger because every way of switching off has to
        # save -- the empty battery, the button on the board, the idle timeout
        # and the button in the app. The app's own button used to skip it.
        self.before_shutdown: Callable[[], Awaitable[None]] | None = None
        # Set in main: the status LED starts blinking the moment a halt or
        # reboot is requested, before saving, so a button press is answered at once.
        self.on_halting: Callable[[bool], None] | None = None

    async def start(self) -> None:
        """Arm the confirmation that this version can actually run."""
        self._arm_confirmation()

    def _arm_confirmation(self) -> None:
        """(Re-)start the grace period after which this version counts as good.

        Armed twice on purpose: once at start-up, for the process that comes up
        after an update, and again when a marker is written. Without the second
        one, an update whose restart never happens (a mock box, or a `systemctl
        restart` that fails — it is fire-and-forget, nobody sees its result)
        would leave the marker armed for ever, and the next time the start limit
        was reached for any reason a perfectly healthy box would be rolled back.
        """
        if self._confirm_task is not None and not self._confirm_task.done():
            self._confirm_task.cancel()
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            # No loop running. Cannot happen on a box, where both callers are
            # async, and must not take an update down if it ever does. Asked
            # before building the coroutine, so none is left unawaited.
            logger.warning("No event loop — the update marker stays armed")
            return
        self._confirm_task = asyncio.create_task(self._confirm_version())

    async def stop(self) -> None:
        if self._confirm_task is not None:
            self._confirm_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._confirm_task
            self._confirm_task = None

    @property
    def _pending_marker(self) -> Path:
        return self._install_dir / UPDATE_PENDING_FILE

    def _mark_update_pending(self, previous_hash: str) -> None:
        """Note which commit to return to if the new one cannot start.

        Written before the restart, because after it this process is gone.
        A failure here is logged and does not abort the update: the box would
        then behave exactly as it did before this safety net existed.
        """
        try:
            self._pending_marker.write_text(
                previous_hash + "\n", encoding="utf-8"
            )
        except OSError:
            logger.exception(
                "Update: could not write %s — a failed start will not roll back",
                self._pending_marker,
            )
            return
        # The grace period of this process has long passed, so nothing would
        # withdraw the marker if the restart below never happened.
        self._arm_confirmation()

    async def _confirm_version(self) -> None:
        """Remove the pending marker once this version has served a while.

        While the marker exists, a service that stops coming up is treated as
        the update's fault. Deleting it is the statement "this version runs".
        """
        await asyncio.sleep(UPDATE_CONFIRM_SECONDS)
        marker = self._pending_marker
        if not marker.exists():
            return
        try:
            marker.unlink()
            logger.info(
                "Update confirmed: this version served for %.0f s, "
                "the rollback marker is gone",
                UPDATE_CONFIRM_SECONDS,
            )
        except OSError:
            logger.exception("Could not remove %s", marker)

    async def get_info(self) -> SystemInfo:
        """Gather system information."""
        info = SystemInfo(
            hostname=platform.node(),
            os_version=platform.platform(),
            python_version=platform.python_version(),
        )

        if self._is_pi:
            info.pi_model = self._read_file("/proc/device-tree/model") or "unknown"
            info.uptime_seconds = self._get_uptime()
            info.cpu_temp = self._get_cpu_temp()
            info.ip_address = await self._get_ip()

            # RAM info
            meminfo = self._read_file("/proc/meminfo") or ""
            for line in meminfo.splitlines():
                if line.startswith("MemTotal:"):
                    info.ram_total_mb = int(line.split()[1]) // 1024
                elif line.startswith("MemAvailable:"):
                    info.ram_used_mb = info.ram_total_mb - int(line.split()[1]) // 1024

            # Disk usage
            try:
                usage = shutil.disk_usage("/")
                info.disk_total_gb = usage.total / (1024**3)
                info.disk_used_gb = usage.used / (1024**3)
            except OSError:
                pass

            # OverlayFS check
            mounts = self._read_file("/proc/mounts") or ""
            info.overlay_active = "overlay / " in mounts

        return info

    async def restart(self) -> None:
        """Restart Tonado service (fire-and-forget so HTTP response is sent first)."""
        if self._is_pi:
            logger.info("Restarting Tonado service...")
            self._fire_and_forget("sudo", "systemctl", "restart", "tonado.service")
        else:
            logger.info("Restart requested (no-op on non-Pi)")

    async def shutdown(self) -> None:
        """Shutdown the system (fire-and-forget so HTTP response is sent first)."""
        if self.on_halting:
            self.on_halting(True)
        await self._save_before_halt()
        if self._is_pi:
            logger.info("System shutdown initiated...")
            # The board cuts the power on a timer: only arm it if we may halt.
            if not await self._may_run("shutdown", "-h", "now"):
                self._stop_blinking()
                delay = 1.0
            else:
                delay = HALT_BLINK_SECONDS
                if self.before_poweroff:
                    await self.before_poweroff()
            self._fire_and_forget("sudo", "shutdown", "-h", "now", delay=delay)
        else:
            logger.info("Shutdown requested (no-op on non-Pi)")

    async def _save_before_halt(self) -> None:
        if not self.before_shutdown:
            return
        try:
            await self.before_shutdown()
        except Exception:
            # A lost resume position must never keep the box from halting: on
            # battery that would mean running on until the cell is flat.
            logger.exception("Saving state before shutdown failed")

    async def _may_run(self, *command: str) -> bool:
        rc, _, stderr = await async_run(["sudo", "-n", "-l", *command])
        if rc != 0:
            logger.error("%s is not permitted: %s", command[0], stderr.strip())
        return rc == 0

    def _stop_blinking(self) -> None:
        """The box keeps running after all, so must the steady LED."""
        if self.on_halting:
            self.on_halting(False)

    async def reboot(self) -> None:
        """Reboot the system (fire-and-forget so HTTP response is sent first)."""
        if self.on_halting:
            self.on_halting(True)
        if self._is_pi:
            logger.info("System reboot initiated...")
            if not await self._may_run("reboot"):
                self._stop_blinking()
                delay = 1.0
            else:
                delay = HALT_BLINK_SECONDS
            self._fire_and_forget("sudo", "reboot", delay=delay)
        else:
            logger.info("Reboot requested (no-op on non-Pi)")

    @staticmethod
    def get_version() -> str:
        return VERSION

    async def _git(self, *args: str) -> tuple[int, str, str]:
        """Run a git command in the install directory."""
        rc, stdout, stderr = await async_run(
            ["git", "-C", str(self._install_dir), *args], timeout=60
        )
        return rc, stdout.strip(), stderr.strip()

    async def check_update(self) -> dict[str, Any]:
        """Check if an update is available via git."""
        if not (self._install_dir / ".git").exists():
            return {"available": False, "error": "Kein Git-Repository"}

        async with self._update_lock:
            return await self._check_update_unlocked()

    async def _check_update_unlocked(self) -> dict[str, Any]:
        try:
            # Explicit refspec: a clone made with --single-branch would never
            # learn about the update branch from a bare `git fetch`.
            remote_ref = f"origin/{UPDATE_BRANCH}"
            rc, _, stderr = await self._git(
                "fetch", "--quiet", "origin",
                f"+refs/heads/{UPDATE_BRANCH}:refs/remotes/{remote_ref}",
            )
            if rc != 0:
                logger.error("Update check: git fetch failed (rc=%d): %s", rc, stderr)
                return {"available": False, "error": UPDATE_CHANNEL_ERROR}

            # Get current and remote version from pyproject.toml
            rc, remote_content, _ = await self._git(
                "show", f"{remote_ref}:pyproject.toml",
            )
            if rc != 0:
                logger.error("Update check: %s has no pyproject.toml", remote_ref)
                return {"available": False, "error": UPDATE_CHANNEL_ERROR}
            remote_version = parse_version(remote_content) or VERSION

            # Get commit count
            rc, commit_log, _ = await self._git(
                "log", f"HEAD..{remote_ref}", "--oneline",
            )
            if rc != 0:
                logger.error("Update check: git log failed (rc=%d)", rc)
                return {"available": False, "error": UPDATE_CHANNEL_ERROR}
            commits = commit_log.splitlines() if commit_log else []

            # Parent-friendly notes of every version between the installed and
            # the new one (WAS-IST-NEU.md); CHANGELOG.md is the developer-facing
            # fallback. The count of improvements is the number of note bullets,
            # never the number of commits, which means nothing to a parent.
            changelog, improvements = "", 0
            if commits:
                for filename in ("WAS-IST-NEU.md", "CHANGELOG.md"):
                    content = await self._remote_file(filename)
                    changelog, improvements = notes_between(content, VERSION, remote_version)
                    if changelog:
                        break
                if not changelog:
                    # No notes for these versions in either file — show commit
                    # subjects as a last-resort hint.
                    changelog = "### Änderungen\n" + "\n".join(
                        f"- {c.split(' ', 1)[1]}" if ' ' in c else f"- {c}"
                        for c in commits
                    )
                    improvements = 0  # commit subjects are not improvements

            return {
                "available": len(commits) > 0,
                "improvements": improvements,
                "changelog": changelog,
                "current_version": VERSION,
                "remote_version": remote_version,
            }
        except Exception as e:
            return {"available": False, "error": str(e)}

    async def _remote_file(self, filename: str) -> str:
        """Content of a file on the update branch, or "" when unreadable."""
        rc, content, _ = await self._git("show", f"origin/{UPDATE_BRANCH}:{filename}")
        return content if rc == 0 else ""

    async def apply_update(self) -> dict[str, Any]:
        """Pull latest changes with rollback on failure, then restart.

        A second apply while one runs (e.g. from another phone) is refused
        at once instead of queueing behind the lock and reporting a
        confusing "already up to date".
        """
        if not (self._install_dir / ".git").exists():
            return {"success": False, "error": "Kein Git-Repository"}

        if self._applying:
            return {
                "success": False,
                "already_running": True,
                "error": UPDATE_ALREADY_RUNNING_ERROR,
            }
        self._applying = True
        try:
            async with self._update_lock:
                return await self._apply_update_unlocked()
        finally:
            self._applying = False

    async def _apply_update_unlocked(self) -> dict[str, Any]:
        # Save current commit for rollback
        rc, current_hash, _ = await self._git("rev-parse", "HEAD")
        if rc != 0:
            return {"success": False, "error": "Git-Status unbekannt"}
        current_hash = current_hash.strip()

        logger.info(
            "Update: starting apply, install_dir=%s, current=%s",
            self._install_dir,
            current_hash,
        )

        try:
            # Discard local changes so pull succeeds even with hotfixes.
            # All local modifications are assumed to be included in the
            # incoming update (committed upstream before release).
            rc_reset, _, stderr_reset = await self._git("reset", "--hard", "HEAD")
            if rc_reset != 0:
                logger.error(
                    "Update: git reset --hard HEAD failed (rc=%d): %s",
                    rc_reset,
                    stderr_reset,
                )
                return {
                    "success": False,
                    "error": "Reset fehlgeschlagen: Arbeitsverzeichnis konnte nicht bereinigt werden.",
                }

            rc_clean, _, stderr_clean = await self._git(
                "clean", "-fd", "web/build/"
            )
            if rc_clean != 0:
                # Non-fatal: clean failing just means stale build artefacts
                # may linger. The update itself can still proceed.
                logger.warning(
                    "Update: git clean web/build/ returned rc=%d: %s",
                    rc_clean,
                    stderr_clean,
                )

            # Pull the update branch (fast-forward only, safe). Remote and
            # branch are explicit because images clone a release tag, which
            # leaves the checkout without a branch; a bare `git pull` fails.
            rc, stdout, stderr = await self._git(
                "pull", "--ff-only", "origin", UPDATE_BRANCH
            )
            if rc != 0:
                logger.error("Update: git pull failed (rc=%d): %s", rc, stderr)
                return {"success": False, "error": UPDATE_DOWNLOAD_ERROR}

            # Verify the pull actually moved HEAD. When the remote has no
            # new commits, pyproject.toml may look "newer" on disk (e.g.
            # after a manual edit that reset() reverted) but HEAD is
            # unchanged — no restart, no pip, no changelog lies.
            rc_new, new_hash, _ = await self._git("rev-parse", "HEAD")
            if rc_new != 0:
                logger.error("Update: post-pull rev-parse failed (rc=%d)", rc_new)
                return {"success": False, "error": "Git-Status nach Pull unbekannt"}
            new_hash = new_hash.strip()

            if new_hash == current_hash:
                logger.info(
                    "Update: already up to date (HEAD unchanged at %s)",
                    current_hash,
                )
                return {
                    "success": True,
                    "no_changes": True,
                    "output": stdout,
                    "old_version": VERSION,
                    "new_version": VERSION,
                    "files_changed": 0,
                    "new_commit_hash": new_hash,
                }

            # Reinstall Python dependencies if pyproject.toml changed
            rc_diff, diff_out, _ = await self._git(
                "diff", f"{current_hash}..HEAD", "--name-only",
            )
            changed_files = diff_out.splitlines() if diff_out else []
            logger.info(
                "Update: pulled to %s (%d files changed)",
                new_hash,
                len(changed_files),
            )

            if "pyproject.toml" in changed_files:
                logger.info(
                    "Update: pip install starting (pyproject changed)"
                )
                venv_pip = self._install_dir / ".venv" / "bin" / "pip"
                if venv_pip.exists():
                    # pip install -e .[pi] on a low-end Pi such as the 3B can take
                    # 60-120s. Use an explicit generous timeout so the
                    # default 30s doesn't trigger a bogus rollback.
                    pip_rc, pip_out, pip_err = await async_run(
                        [
                            str(venv_pip),
                            "install",
                            "-e",
                            ".[pi]",
                            "--quiet",
                        ],
                        timeout=600,
                    )
                    if pip_rc != 0:
                        logger.error(
                            "Update: pip install failed (rc=%d): stdout=%s stderr=%s — rolling back",
                            pip_rc,
                            pip_out.strip(),
                            pip_err.strip(),
                        )
                        await self._rollback(current_hash, reinstall=True)
                        return {
                            "success": False,
                            "error": "Abhängigkeiten konnten nicht installiert werden. Rollback durchgeführt.",
                        }

            # Refresh the root-owned side (helper scripts + systemd units).
            # The checkout belongs to the service user, so root never
            # executes anything from it — the copies under
            # /usr/local/lib/tonado and /etc/systemd/system are what runs,
            # and they only change when this helper re-installs them.
            system_refreshed = await self._refresh_system_files(changed_files)

            # Get new version
            new_version = _read_version()
            logger.info(
                "Update applied: %s → %s (hash=%s)",
                VERSION,
                new_version,
                new_hash,
            )

            # Name the commit to return to before handing control to the
            # new code: if it cannot start, this process is no longer around
            # to decide anything. tonado-rollback.service takes over from here.
            self._mark_update_pending(current_hash)

            # Restart service (fire-and-forget). The new commit hash lets
            # the client poll /api/system/info and confirm the restart
            # actually picked up the new code.
            await self.restart()

            return {
                "success": True,
                "output": stdout,
                "old_version": VERSION,
                "new_version": new_version,
                "files_changed": len(changed_files),
                "new_commit_hash": new_hash,
                "system_files_refreshed": system_refreshed,
            }
        except Exception:
            # Rollback on any unexpected error. Don't reinstall deps — the
            # pip step hasn't been reached yet in this branch.
            logger.exception("Update failed — rolling back")
            await self._rollback(current_hash, reinstall=False)
            return {
                "success": False,
                "error": "Das Update ist fehlgeschlagen. Die Box ist wieder "
                "auf dem alten Stand. Bitte versuche es später noch einmal.",
            }

    async def _refresh_system_files(self, changed_files: list[str]) -> bool:
        """Re-install the root-owned helpers and units after an update.

        Returns True when the refresh ran successfully. A failure is logged
        but never rolls the app back: the box keeps running on the previous
        helper scripts and units, which is a stale system side, not a broken
        one. Skipped when the update touched nothing under ``system/``.
        """
        if not any(f.startswith("system/") for f in changed_files):
            return False
        helper = Path(SYSTEM_UPDATE_SCRIPT)
        if not helper.exists():
            logger.warning(
                "Update: %s missing — system files not refreshed, "
                "helper scripts and units stay at their installed version",
                SYSTEM_UPDATE_SCRIPT,
            )
            return False
        rc, out, err = await async_run(
            ["sudo", SYSTEM_UPDATE_SCRIPT], timeout=300
        )
        if rc != 0:
            logger.error(
                "Update: %s failed (rc=%d): stdout=%s stderr=%s — "
                "app code is new, system files are stale",
                SYSTEM_UPDATE_SCRIPT,
                rc,
                out.strip(),
                err.strip(),
            )
            return False
        logger.info("Update: system files refreshed (%s)", out.strip())
        return True

    async def _rollback(self, commit_hash: str, *, reinstall: bool) -> None:
        """Reset working tree and, when requested, reinstall deps from pyproject.

        ``reinstall`` is only set after pip has already run — otherwise the
        installed packages still match the previous pyproject and there's
        nothing to repair.
        """
        try:
            rc_reset, _, stderr_reset = await self._git(
                "reset", "--hard", commit_hash
            )
            if rc_reset != 0:
                # Rollback reset failed — the working tree is now officially
                # inconsistent (neither old nor new). Surface loudly so an
                # operator has a chance to intervene.
                logger.error(
                    "Rollback: git reset --hard %s failed (rc=%d): %s — working tree inconsistent",
                    commit_hash,
                    rc_reset,
                    stderr_reset,
                )
                return
        except Exception:
            logger.exception("git reset during rollback failed")
            return
        if not reinstall:
            return
        venv_pip = self._install_dir / ".venv" / "bin" / "pip"
        if not venv_pip.exists():
            return
        # Same rationale as the forward install: pip on a low-end Pi can
        # take a minute or two, so override the 30s default.
        pip_rc, pip_out, pip_err = await async_run(
            [str(venv_pip), "install", "-e", ".[pi]", "--quiet"],
            timeout=600,
        )
        if pip_rc != 0:
            logger.error(
                "Rollback pip reinstall returned rc=%d: stdout=%s stderr=%s — deps may be inconsistent",
                pip_rc,
                pip_out.strip(),
                pip_err.strip(),
            )

    async def enable_overlay(self) -> bool:
        """Enable read-only root filesystem with OverlayFS."""
        if not self._is_pi:
            return False
        # Uses raspi-config to enable overlay
        result = await self._run("raspi-config", "nonint", "enable_overlayfs")
        return result == 0

    async def disable_overlay(self) -> bool:
        """Disable OverlayFS (make root writable again)."""
        if not self._is_pi:
            return False
        result = await self._run("raspi-config", "nonint", "disable_overlayfs")
        return result == 0

    async def setup_watchdog(self) -> None:
        """No-op until systemd-notify integration is complete (K7).

        Previous implementation enabled dtparam=watchdog=on without a ticker,
        which would have rebooted the Pi every ~15s once /dev/watchdog was
        opened. Neutralised to prevent accidental bricking; a proper
        WatchdogSec= + sd_notify loop will land post-Beta.
        """
        logger.warning(
            "setup_watchdog() invoked but disabled until systemd-notify "
            "integration lands (K7)."
        )

    # --- Helpers ---

    @staticmethod
    def _fire_and_forget(*cmd: str, delay: float = 1.0) -> None:
        """Schedule a system command after a short delay.

        The delay gives FastAPI enough time to send the HTTP response
        before the process is killed (restart) or the system goes down
        (reboot/shutdown).  The subprocess is fully detached so it
        survives this Python process being terminated.
        """
        import subprocess  # noqa: delayed import — only used for power commands

        async def _run_after_delay() -> None:
            await asyncio.sleep(delay)
            try:
                subprocess.Popen(
                    list(cmd),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
            except Exception as exc:
                logger.error("Fire-and-forget command failed: %s — %s", cmd, exc)

        asyncio.get_running_loop().create_task(_run_after_delay())

    @staticmethod
    def _read_file(path: str) -> str | None:
        try:
            return Path(path).read_text().strip("\x00").strip()
        except (OSError, UnicodeDecodeError):
            return None

    @staticmethod
    def _get_uptime() -> float:
        try:
            content = Path("/proc/uptime").read_text()
            return float(content.split()[0])
        except (OSError, ValueError):
            return 0

    @staticmethod
    def _get_cpu_temp() -> float:
        try:
            content = Path("/sys/class/thermal/thermal_zone0/temp").read_text()
            return int(content.strip()) / 1000.0
        except (OSError, ValueError):
            return 0

    @staticmethod
    async def _get_ip() -> str:
        rc, stdout, _ = await async_run(["hostname", "-I"], timeout=5)
        if rc == 0 and stdout.strip():
            return stdout.strip().split()[0]
        return ""

    @staticmethod
    async def _run(*cmd: str, timeout: float = 60) -> int:
        """Run a command and return its exit code.

        The default is bumped to 60s (async_run defaults to 30s) so short
        system helpers like raspi-config have a bit more headroom. Callers
        with unclear durations (pip install, apt) MUST pass an explicit
        ``timeout`` — in practice those call sites use ``async_run``
        directly to also capture stderr.
        """
        rc, _, _ = await async_run(list(cmd), timeout=timeout)
        return rc
