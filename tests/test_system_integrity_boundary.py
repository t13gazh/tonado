"""Guards for the integrity boundary between service code and root code (K-6).

The repo checkout belongs to the service user, because the app updates itself
with ``git pull`` as that user. Everything root executes must therefore live
outside the checkout — otherwise one appended line in a sudo-granted helper
is a root shell. These tests fail if a future change moves a root-executed
path back into /opt/tonado.
"""

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SYSTEM = REPO / "system"
LIB_DIR = "/usr/local/lib/tonado"

# The helpers root runs: two via sudoers grants, two via oneshot units, plus
# the updater that keeps the root-owned copies current.
ROOT_HELPERS = [
    "setup-ap.sh",
    "apply-audio-overlay.sh",
    "firstrun.sh",
    "imager-wifi-probe.sh",
    "update-system.sh",
    "audio-keepalive.sh",
    "rollback.sh",
]
UNITS = [
    "tonado.service",
    "tonado-ap.service",
    "firstrun.service",
    "imager-wifi-probe.service",
    "tonado-audio.service",
    "tonado-rollback.service",
]


def test_sudoers_grants_never_point_into_the_checkout() -> None:
    sudoers = (SYSTEM / "sudoers.d" / "tonado").read_text(encoding="utf-8")
    grants = [
        line for line in sudoers.splitlines() if "NOPASSWD:" in line
    ]
    assert grants, "sudoers drop-in has no grants — parsing broke"
    for line in grants:
        assert "/opt/tonado" not in line, (
            f"sudo grant executes from the service-user-owned checkout: {line}"
        )


@pytest.mark.parametrize("unit", UNITS)
def test_units_exec_outside_the_checkout(unit: str) -> None:
    text = (SYSTEM / unit).read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.startswith(("ExecStart=", "ExecStop=")):
            path = line.split("=", 1)[1].split()[0]
            # tonado.service runs the app itself as the service user — that
            # one is supposed to live in the checkout.
            if unit == "tonado.service":
                continue
            assert path.startswith(LIB_DIR), (
                f"{unit}: root-executed {path} must live under {LIB_DIR}"
            )


@pytest.mark.parametrize("helper", ROOT_HELPERS)
def test_installers_copy_every_root_helper(helper: str) -> None:
    """Both install paths must place the helper in the root-owned dir.

    A helper that is granted in sudoers but never copied means the feature
    silently fails on a box (sudo would run a missing file).
    """
    installers = [
        SYSTEM / "install.sh",
        REPO
        / "scripts"
        / "pi-gen-stage"
        / "stage-tonado"
        / "04-tonado-finalize"
        / "00-run.sh",
    ]
    for installer in installers:
        text = installer.read_text(encoding="utf-8")
        assert helper in text, f"{installer.name} never installs {helper}"
        assert LIB_DIR in text, f"{installer.name} never writes to {LIB_DIR}"


def test_python_callers_use_the_root_owned_paths() -> None:
    captive = (REPO / "core" / "services" / "captive_portal.py").read_text(
        encoding="utf-8"
    )
    wizard = (REPO / "core" / "services" / "setup_wizard.py").read_text(
        encoding="utf-8"
    )
    assert f'"{LIB_DIR}/setup-ap.sh"' in captive
    assert f'"{LIB_DIR}/apply-audio-overlay.sh"' in wizard


def test_update_system_script_takes_no_arguments() -> None:
    """Fixed argv is what makes the sudoers grant safe."""
    script = (SYSTEM / "update-system.sh").read_text(encoding="utf-8")
    assert 'if [ "$#" -ne 0 ]; then' in script
    # It must fetch its own copy instead of reading the writable checkout.
    assert "git clone" in script
    assert "/opt/tonado/system" not in script
