"""The settings directory is private, on new boxes and on the two that exist.

``/opt/tonado/config`` holds the parent PIN hash, the WiFi password and the
token secret this box signs logins with. New installations and new images
create it with 700 and the database with 600. The boxes installed before that
still have 755/644 — and the mpd user is a member of the service user's group,
so any other program on the box reads all three.

Tightening the mode on a running box is an update-path job, which is why the
lines live in ``update-system.sh``. ``chmod`` is shimmed here rather than
measured: a workstation's filesystem does not carry POSIX modes, so what is
asserted is that the right paths are tightened and that a link is never
followed.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
UPDATE_SH = REPO / "system" / "update-system.sh"
INSTALL_SH = REPO / "system" / "install.sh"
FINALIZE = (
    REPO
    / "scripts"
    / "pi-gen-stage"
    / "stage-tonado"
    / "04-tonado-finalize"
    / "00-run.sh"
)

BASH = shutil.which("bash")
needs_bash = pytest.mark.skipif(BASH is None, reason="bash not available")


def test_a_fresh_installation_creates_it_private() -> None:
    assert 'install -d -o "$TONADO_USER" -g "$TONADO_USER" -m 700 "$CONFIG_DIR"' in (
        INSTALL_SH.read_text(encoding="utf-8")
    )


def test_an_image_creates_it_private() -> None:
    assert "install -d -o pi -g pi -m 700 /opt/tonado/config" in (
        FINALIZE.read_text(encoding="utf-8")
    )


# --------------------------------------------------------------------------
# The catch-up for boxes that are already out there, run for real
# --------------------------------------------------------------------------


def _perm_block() -> str:
    text = UPDATE_SH.read_text(encoding="utf-8")
    start = text.index("CONFIG_DIR=/opt/tonado/config")
    end = text.index("\nsystemctl daemon-reload", start)
    return text[start:end]


def _fake_box(tmp_path: Path, *, as_link: bool = False):
    real = tmp_path / "config"
    real.mkdir()
    for name in ("tonado.db", "tonado.db-wal"):
        (real / name).write_text("x", encoding="utf-8")
    # A file the block must leave alone: only the named three are tightened,
    # never a glob over whatever the service user put there.
    (real / "notes.txt").write_text("x", encoding="utf-8")

    target = real
    if as_link:
        target = tmp_path / "linked"
        try:
            target.symlink_to(real, target_is_directory=True)
        except OSError as exc:  # pragma: no cover - needs Developer Mode on Windows
            pytest.skip(f"cannot create a symlink here: {exc}")

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    calls = tmp_path / "chmod.log"
    (bin_dir / "chmod").write_text(
        f'#!/bin/bash\necho "$*" >> "{calls}"\n', encoding="utf-8"
    )
    (bin_dir / "chmod").chmod(0o755)

    body = _perm_block().replace(
        "CONFIG_DIR=/opt/tonado/config", f'CONFIG_DIR="{target}"'
    )
    assert "/opt/tonado" not in body, "an absolute path was left in the block"
    script = tmp_path / "block.sh"
    script.write_text("#!/bin/bash\nset -euo pipefail\n" + body, encoding="utf-8")

    def run():
        return subprocess.run(
            [BASH, str(script)],
            capture_output=True,
            text=True,
            env={**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"},
        )

    return {"run": run, "calls": calls, "dir": target}


@needs_bash
def test_the_directory_and_its_database_are_tightened(tmp_path: Path) -> None:
    box = _fake_box(tmp_path)
    result = box["run"]()
    assert result.returncode == 0, result.stderr
    lines = box["calls"].read_text(encoding="utf-8").splitlines()
    assert f'700 {box["dir"]}' in lines
    assert f'600 {box["dir"]}/tonado.db' in lines
    assert f'600 {box["dir"]}/tonado.db-wal' in lines
    # The index was not there, so nothing was attempted on it.
    assert not any("tonado.db-shm" in line for line in lines)
    assert not any("notes.txt" in line for line in lines), (
        "the block touches files it does not own the meaning of"
    )


def test_the_link_is_refused_before_anything_is_touched() -> None:
    """Asserted on the text as well as run below: creating a symlink needs a
    privilege Windows does not hand out, so the run skips on the machine this
    is developed on and nothing else would check the guard there.
    """
    block = _perm_block()
    link_at = block.index('if [ -L "$CONFIG_DIR" ]')
    chmod_at = block.index("chmod 700")
    assert link_at < chmod_at, "the mode is changed before the link is ruled out"
    assert 'elif [ -d "$CONFIG_DIR" ]' in block, (
        "without the elif a linked directory falls through to the chmod anyway"
    )


@needs_bash
def test_a_linked_directory_is_reported_not_followed(tmp_path: Path) -> None:
    """``/opt/tonado`` belongs to the service user. A chmod through a link
    would be root relaxing a file of that user's choosing."""
    box = _fake_box(tmp_path, as_link=True)
    result = box["run"]()
    assert result.returncode == 0, result.stderr
    assert "is a link" in result.stderr
    assert not box["calls"].exists(), "chmod ran on a link's target"
