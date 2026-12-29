"""One unit file for every box, whatever the service user is called.

``system/tonado.service`` used to name the user "pi" outright, while
``system/install.sh`` wrote a second, generated copy of the same unit with the
installing user in it. Both are installed to the same path: the next app update
runs ``update-system.sh``, which overwrote the generated copy with the repo's
file — a box whose user is not called pi was left with a unit it cannot start
and a media directory that does not belong to the service.

The unit now carries ``%TONADO_USER%``, like the sudoers drop-in next to it,
and the three paths that install it put the real name in. A copy that still
held the placeholder would be just as dead as the wrong name, so each path
refuses one instead of installing it.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
UNIT = REPO / "system" / "tonado.service"
INSTALL_SH = REPO / "system" / "install.sh"
UPDATE_SH = REPO / "system" / "update-system.sh"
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


# --------------------------------------------------------------------------
# The template
# --------------------------------------------------------------------------


def test_the_unit_names_the_service_user_as_a_placeholder() -> None:
    unit = UNIT.read_text(encoding="utf-8")
    assert "User=%TONADO_USER%" in unit
    assert "Group=%TONADO_USER%" in unit
    assert "Environment=TONADO_MEDIA_DIR=/home/%TONADO_USER%/tonado/media" in unit


def test_no_line_of_the_unit_hardcodes_pi() -> None:
    """Including the commented hardening block: someone uncommenting
    ``ReadWritePaths`` with /home/pi in it hands the service a directory that
    is not its own, and the music disappears without an error message."""
    offenders = [
        line
        for line in UNIT.read_text(encoding="utf-8").splitlines()
        if "/home/pi" in line or line.strip() in ("User=pi", "Group=pi")
    ]
    assert not offenders, f"tonado.service still hardcodes the user pi: {offenders}"


def test_the_installer_no_longer_carries_a_second_copy_of_the_unit() -> None:
    """The drift this guards against is the reason for the placeholder."""
    installer = INSTALL_SH.read_text(encoding="utf-8")
    assert "<<SERVICE" not in installer, (
        "install.sh writes its own unit again — update-system.sh will overwrite it"
    )
    assert '"$TONADO_DIR/system/tonado.service"' in installer


# --------------------------------------------------------------------------
# All three install paths substitute, and refuse a leftover placeholder
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path,expected_user",
    [
        (INSTALL_SH, "${TONADO_USER}"),
        (UPDATE_SH, "${TONADO_USER}"),
        (FINALIZE, "pi"),
    ],
    ids=["installer", "update", "image"],
)
def test_every_path_replaces_the_placeholder(path: Path, expected_user: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert f"s/%TONADO_USER%/{expected_user}/g" in text, (
        f"{path.name} installs the unit without substituting the service user"
    )


@pytest.mark.parametrize("path", [INSTALL_SH, UPDATE_SH, FINALIZE], ids=lambda p: p.name)
def test_every_path_refuses_a_unit_that_still_holds_the_placeholder(path: Path) -> None:
    assert "grep -q '%TONADO_USER%'" in path.read_text(encoding="utf-8"), (
        f"{path.name} would install a unit with no service user in it"
    )


def test_the_name_comes_from_the_installation_not_from_an_argument() -> None:
    """``update-system.sh`` takes no arguments on purpose — it is invoked
    through sudo with a fixed argv. The user it substitutes is read from the
    owner of the installation, the same value the sudoers drop-in uses."""
    assert """TONADO_USER="$(stat -c '%U' /opt/tonado 2>/dev/null || echo pi)\"""" in (
        UPDATE_SH.read_text(encoding="utf-8")
    )


# --------------------------------------------------------------------------
# The update path's unit loop, run for real
# --------------------------------------------------------------------------


def _unit_loop() -> str:
    """The unit-install loop of update-system.sh, verbatim."""
    text = UPDATE_SH.read_text(encoding="utf-8")
    start = text.index('for u in "${UNITS[@]}"; do')
    end = text.index("\ndone", start) + len("\ndone")
    return text[start:end]


def _fake_units(tmp_path: Path, *, break_sed: bool = False):
    """Runs the loop against a throwaway source and unit directory.

    ``break_sed`` shadows sed with a shim that copies its input unchanged —
    the one realistic way the placeholder survives into an installed unit, and
    the case the guard exists for.
    """
    src = tmp_path / "src"
    src.mkdir(exist_ok=True)
    (src / "tonado.service").write_text(
        "[Service]\nUser=%TONADO_USER%\n"
        "Environment=TONADO_MEDIA_DIR=/home/%TONADO_USER%/tonado/media\n",
        encoding="utf-8",
    )

    unit_dir = tmp_path / "units"
    unit_dir.mkdir(exist_ok=True)
    installed = unit_dir / "tonado.service"
    installed.write_text("[Service]\nUser=previous\n", encoding="utf-8")

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    (bin_dir / "chown").write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
    if break_sed:
        # argv is `sed <script> <file>`; hand back the file untouched.
        (bin_dir / "sed").write_text('#!/bin/bash\ncat "${@: -1}"\n', encoding="utf-8")
    for f in bin_dir.iterdir():
        f.chmod(0o755)

    body = _unit_loop().replace("chmod 644 ", "true ")  # no modes on a workstation
    script = tmp_path / "loop.sh"
    script.write_text(
        "#!/bin/bash\nset -euo pipefail\n"
        'UNITS=(tonado.service)\nTONADO_USER="hoerbert"\n'
        f'SRC="{src}"\nUNIT_DIR="{unit_dir}"\n' + body,
        encoding="utf-8",
    )

    def run():
        return subprocess.run(
            [BASH, str(script)],
            capture_output=True,
            text=True,
            env={**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"},
        )

    return {"run": run, "installed": installed}


@needs_bash
def test_the_installed_unit_names_the_real_service_user(tmp_path: Path) -> None:
    box = _fake_units(tmp_path)
    result = box["run"]()
    assert result.returncode == 0, result.stderr
    text = box["installed"].read_text(encoding="utf-8")
    assert "User=hoerbert" in text
    assert "/home/hoerbert/tonado/media" in text
    assert "%TONADO_USER%" not in text


@needs_bash
def test_a_failed_substitution_leaves_the_running_unit_in_place(tmp_path: Path) -> None:
    """The box keeps a unit that works instead of getting one that cannot
    start — and the update reports the failure rather than success."""
    box = _fake_units(tmp_path, break_sed=True)
    result = box["run"]()
    assert result.returncode != 0
    assert "%TONADO_USER%" in result.stderr
    assert box["installed"].read_text(encoding="utf-8") == "[Service]\nUser=previous\n"
    assert not list(box["installed"].parent.glob(".*.new")), (
        "the rejected candidate was left behind next to the unit"
    )
