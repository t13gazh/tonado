"""The only supported way to deliver an update to the boxes.

Boxes update from the `release` branch. `main` is the working state and never
reaches a box. This tool moves `release` forward after it has checked that
what it ships is tested, documented and builds, and that the version number
changes (that is what a parent sees after an update).

    python tools/release.py --version 0.4.3-beta            # hotfix, no image
    python tools/release.py --version 0.4.3-beta --tag      # also builds an image
    python tools/release.py --version 0.4.3-beta --dry-run  # checks only

A hotfix is a commit on `main` that is tested, then this tool. A tag
(`--tag`) additionally starts the ~55 minute image build; use it only when
the image or `system/` changed. Candidates (`-rcN`) are tagged by hand and
never touch `release`. See docs/fuer-entwickler/release-prozess.md.

The checks run in this tool, not on GitHub. The ruleset on `release` only
guarantees that history is never rewritten or deleted; anyone with push
rights could still push by hand. This tool is the convenience that makes the
careful path the easy one, not a lock.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

BRANCH = "release"
VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta))?$")
UNRELEASED = "## [Unreleased]"

# (stdout, returncode) of a command run in the repo; injected for tests.
Run = Callable[[list[str]], tuple[str, int]]


class ReleaseError(Exception):
    """A check failed; nothing has been changed or pushed."""


def parse_version(version: str) -> tuple[int, int, int, int]:
    """Sortable form: numbers first, a pre-release stage never beats a plain one."""
    match = VERSION_RE.match(version)
    if not match:
        raise ReleaseError(
            f"Version '{version}' passt nicht: erwartet z. B. 0.4.3-beta (X.Y.Z[-alpha|-beta])."
        )
    major, minor, patch, stage = match.groups()
    rank = {"alpha": 0, "beta": 1, None: 2}[stage]
    return int(major), int(minor), int(patch), rank


def check_version_bumped(current: str, new: str) -> None:
    if parse_version(new) <= parse_version(current):
        raise ReleaseError(
            f"Version {new} ist nicht höher als die aktuelle {current}. "
            "Jede Auslieferung zählt hoch, auch ein Hotfix."
        )


def read_project_version(pyproject_text: str) -> str:
    match = re.search(r'^version\s*=\s*"([^"]+)"', pyproject_text, re.M)
    if not match:
        raise ReleaseError("pyproject.toml: keine Zeile `version = \"...\"` gefunden.")
    return match.group(1)


def bump_pyproject(text: str, new: str) -> str:
    return re.sub(r'^(version\s*=\s*)"[^"]+"', rf'\1"{new}"', text, count=1, flags=re.M)


def bump_package_json(text: str, old: str, new: str) -> str:
    return re.sub(rf'"version":\s*"{re.escape(old)}"', f'"version": "{new}"', text, count=1)


def bump_package_lock(text: str, old: str, new: str) -> str:
    """The lockfile names the project twice (top level and the root package)."""
    return re.sub(rf'"version":\s*"{re.escape(old)}"', f'"version": "{new}"', text, count=2)


def bump_readme(text: str, old: str, new: str) -> str:
    """Badge (`version-0.4.1--beta-blue`) and the version in the Status section."""
    text = text.replace(
        f"version-{old.replace('-', '--')}-blue", f"version-{new.replace('-', '--')}-blue"
    )
    head, sep, status = text.partition("## Status")
    old_base, new_base = old.split("-", 1)[0], new.split("-", 1)[0]
    return head + sep + status.replace(f"(v{old_base})", f"(v{new_base})", 1)


def promote_unreleased(text: str, version: str, today: str, *, what: str) -> str:
    """Turn `## [Unreleased]` into `## [version] — date` and open a new, empty one.

    Refuses an empty section: a release with no notes would show parents an
    empty update dialog.
    """
    lines = text.split("\n")
    try:
        start = lines.index(UNRELEASED)
    except ValueError:
        raise ReleaseError(f"{what}: Abschnitt '{UNRELEASED}' fehlt.") from None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## [")), len(lines))
    body = [ln for ln in lines[start + 1 : end] if ln.strip()]
    if not body:
        raise ReleaseError(f"{what}: '{UNRELEASED}' ist leer, es gibt nichts auszuliefern.")
    if f"## [{version}]" in text:
        raise ReleaseError(f"{what}: Abschnitt für {version} existiert schon.")
    lines[start : start + 1] = [UNRELEASED, "", f"## [{version}] — {today}"]
    return "\n".join(lines)


def push_command(tag: str | None) -> list[str]:
    """One atomic push: main and release move together or not at all. Never forced."""
    cmd = ["git", "push", "--atomic", "origin", "main:main", f"main:{BRANCH}"]
    if tag:
        # Exactly this tag, never --tags.
        cmd.append(f"refs/tags/{tag}:refs/tags/{tag}")
    return cmd


def _git(run: Run, *args: str) -> str:
    out, code = run(["git", *args])
    if code != 0:
        raise ReleaseError(f"git {' '.join(args)} ist fehlgeschlagen:\n{out.strip()}")
    return out.strip()


def check_repo_state(run: Run, *, tag: str | None) -> None:
    """Clean, on main, equal to origin/main, and `release` is behind it."""
    if _git(run, "rev-parse", "--abbrev-ref", "HEAD") != "main":
        raise ReleaseError("Nicht auf `main`. Releases entstehen nur aus `main`.")
    if _git(run, "status", "--porcelain", "--untracked-files=no"):
        raise ReleaseError("Der Arbeitsbaum hat uncommittete Änderungen.")
    _git(run, "fetch", "--quiet", "origin")
    head = _git(run, "rev-parse", "HEAD")
    if head != _git(run, "rev-parse", "origin/main"):
        raise ReleaseError(
            "`main` ist nicht gleich `origin/main` (ungepushte oder fehlende Commits). "
            "Erst pushen bzw. pullen: geliefert wird nur, was auf GitHub steht."
        )
    _, code = run(["git", "merge-base", "--is-ancestor", f"origin/{BRANCH}", "HEAD"])
    if code != 0:
        raise ReleaseError(
            f"`origin/{BRANCH}` ist kein Vorfahre von `main` (fehlt oder wurde umgeschrieben). "
            "Der Kanal darf nur vorwärts laufen."
        )
    if tag:
        if _git(run, "tag", "--list", tag):
            raise ReleaseError(f"Tag {tag} existiert schon lokal.")
        if _git(run, "ls-remote", "--tags", "origin", f"refs/tags/{tag}"):
            raise ReleaseError(f"Tag {tag} existiert schon auf GitHub.")


def check_frontend_fresh(run: Run) -> None:
    """The committed web/build must be at least as new as web/src.

    Compared by commit time, not by rebuilding: the build is not
    byte-reproducible (SvelteKit stamps it), and file mtimes mean nothing
    after a checkout.
    """
    src = _git(run, "log", "-1", "--format=%ct", "--", "web/src")
    build = _git(run, "log", "-1", "--format=%ct", "--", "web/build")
    if src and (not build or int(build) < int(src)):
        raise ReleaseError(
            "web/build ist älter als web/src: Frontend neu bauen (`npm run build` in web/) "
            "und den Build committen."
        )


def run_gates(run: Run) -> None:
    """Tests and the documentation guard. Slow on purpose; no way to skip them."""
    for label, cmd in (
        ("Doku-Wächter", [sys.executable, "tools/check_docs.py"]),
        ("Tests", [sys.executable, "-m", "pytest", "-q", "-x"]),
    ):
        out, code = run(cmd)
        if code != 0:
            raise ReleaseError(f"{label} rot:\n{out.strip()[-1500:]}")


def release(
    *,
    version: str,
    tag_it: bool,
    dry_run: bool,
    confirm: Callable[[str], bool],
    run: Run,
    root: Path = REPO_ROOT,
    today: str | None = None,
) -> list[str]:
    """Run every check, then (unless dry_run) commit, push and tag. Returns the log."""
    log: list[str] = []
    tag = f"v{version}" if tag_it else None
    today = today or date.today().isoformat()

    current = read_project_version((root / "pyproject.toml").read_text(encoding="utf-8"))
    check_version_bumped(current, version)
    check_repo_state(run, tag=tag)
    check_frontend_fresh(run)

    # Everything that names the version is changed first and the gates run on
    # that final tree: tests such as test_version_consistency only mean
    # something after the bump. Any refusal puts every file back.
    edits = {
        "pyproject.toml": lambda t: bump_pyproject(t, version),
        "web/package.json": lambda t: bump_package_json(t, current, version),
        "web/package-lock.json": lambda t: bump_package_lock(t, current, version),
        "README.md": lambda t: bump_readme(t, current, version),
        "CHANGELOG.md": lambda t: promote_unreleased(t, version, today, what="CHANGELOG.md"),
        "WAS-IST-NEU.md": lambda t: promote_unreleased(t, version, today, what="WAS-IST-NEU.md"),
    }
    originals = {name: (root / name).read_bytes() for name in edits}

    def restore() -> None:
        for name, data in originals.items():
            (root / name).write_bytes(data)

    try:
        for name, edit in edits.items():
            text = originals[name].decode("utf-8").replace("\r\n", "\n")
            edited = edit(text)
            if edited == text:
                raise ReleaseError(
                    f"{name}: nennt die Version {current} nicht, nichts zum Hochzählen. "
                    "Die Versionsstellen sind uneinheitlich, erst angleichen."
                )
            (root / name).write_text(edited, encoding="utf-8", newline="")
        run_gates(run)
        log.append("Alle Prüfungen bestanden (nach dem Hochzählen der Version).")
        if dry_run:
            log.append("Probelauf: nichts verändert, nichts gepusht.")
            restore()
            return log
        answer = (
            f"Version {version} auf `{BRANCH}` ausliefern"
            + (f" und Tag {tag} setzen (startet den Image-Bau)" if tag else " (ohne Image)")
            + "? Danach holen die Boxen sie über den Update-Knopf."
        )
        if not confirm(answer):
            raise ReleaseError("Abgebrochen, nichts verändert.")
    except BaseException:
        restore()
        raise

    _git(run, "add", *edits)
    _git(run, "commit", "-m", f"chore(release): {version}")
    if tag:
        _git(run, "tag", "-a", tag, "-m", f"Tonado {version}")
    out, code = run(push_command(tag))
    if code != 0:
        raise ReleaseError(
            f"Push fehlgeschlagen, `{BRANCH}` ist unverändert:\n{out.strip()}\n"
            "Lokal liegt der Release-Commit; nach der Fehlerbehebung `git push --atomic origin "
            f"main:main main:{BRANCH}` wiederholen."
        )
    remote = _git(run, "ls-remote", "origin", f"refs/heads/{BRANCH}").split()[0]
    if remote != _git(run, "rev-parse", "HEAD"):
        raise ReleaseError(f"`origin/{BRANCH}` steht nach dem Push nicht auf dem Release-Commit.")
    log.append(f"{version} ausgeliefert: origin/{BRANCH} = {remote[:8]}.")
    return log


def _real_run(cmd: list[str]) -> tuple[str, int]:
    # errors="replace": a child printing a byte that is not UTF-8 (pytest on
    # Windows does) must not leave stdout as None and crash the release.
    proc = subprocess.run(
        cmd, cwd=REPO_ROOT, capture_output=True, text=True, encoding="utf-8",
        errors="replace", check=False,
    )
    return (proc.stdout or "") + (proc.stderr or ""), proc.returncode


def _ask(question: str) -> bool:
    return input(f"{question} Zum Bestätigen `ja` eintippen: ").strip().lower() == "ja"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--version", required=True, help="neue Version, z. B. 0.4.3-beta")
    parser.add_argument("--tag", action="store_true", help="zusätzlich Tag v<version> (Image-Bau)")
    parser.add_argument("--dry-run", action="store_true", help="nur prüfen")
    args = parser.parse_args(argv)
    try:
        for line in release(
            version=args.version,
            tag_it=args.tag,
            dry_run=args.dry_run,
            confirm=_ask,
            run=_real_run,
        ):
            print(line)
    except ReleaseError as err:
        print(f"ABBRUCH: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
