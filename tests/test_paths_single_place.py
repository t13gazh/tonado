"""One database in one place, whichever way a box was installed.

The divergence this guards against was real: the image put the database in
``/opt/tonado/config``, a script installation in the service user's home, and
nothing connected the two values. The systemd units meanwhile look for
``/opt/tonado/config/.setup-complete`` by absolute path, so a script-installed
box kept its database in one directory and its setup marker in another.

Four places name these paths — ``core/settings.py``, ``system/install.sh``,
``system/tonado.service`` and the pi-gen finalize stage — and nothing but a
test can keep them equal, because each one is a different language.
"""

import re
from pathlib import Path

import pytest

from core.settings import Settings

REPO = Path(__file__).resolve().parent.parent
INSTALL_SH = REPO / "system" / "install.sh"
UNIT = REPO / "system" / "tonado.service"
FINALIZE = (
    REPO
    / "scripts"
    / "pi-gen-stage"
    / "stage-tonado"
    / "04-tonado-finalize"
    / "00-run.sh"
)

CONFIG_DIR = "/opt/tonado/config"
DB_PATH = f"{CONFIG_DIR}/tonado.db"


def _shell_var(text: str, name: str) -> str:
    """The value a top-level `NAME="..."` assignment gives, once expanded.

    Only the two variables this test cares about are substituted; anything
    else left over would show up as a literal `$` and fail the assertions.
    """
    values = {}
    for var in ("TONADO_DIR", "CONFIG_DIR", "MEDIA_DIR"):
        m = re.search(rf'^{var}="([^"]*)"', text, re.MULTILINE)
        if m:
            values[var] = m.group(1)
    if name not in values:
        pytest.fail(f"{INSTALL_SH.name} has no top-level {name}= assignment")
    value = values[name]
    for var, other in values.items():
        value = value.replace(f"${{{var}}}", other).replace(f"${var}", other)
    return value


def test_the_installer_puts_the_configuration_next_to_the_program() -> None:
    assert _shell_var(INSTALL_SH.read_text(encoding="utf-8"), "CONFIG_DIR") == CONFIG_DIR


def test_installer_and_unit_hand_the_app_the_same_database() -> None:
    """Both, because the installer no longer writes a unit of its own: it
    installs ``system/tonado.service`` and substitutes the service user. The
    database path therefore comes from that file, and the installer's own
    CONFIG_DIR has to agree with it — it is the directory the installer
    creates, moves an old database into and sets the mode on.
    """
    installer = INSTALL_SH.read_text(encoding="utf-8")
    assert _shell_var(installer, "CONFIG_DIR") == CONFIG_DIR
    assert "<<SERVICE" not in installer, (
        "install.sh writes a second unit again — it can name another database"
    )
    assert '"$TONADO_DIR/system/tonado.service"' in installer

    unit = UNIT.read_text(encoding="utf-8")
    assert f"Environment=TONADO_DB_PATH={DB_PATH}" in unit


def test_the_default_in_the_code_is_the_same_place() -> None:
    """A development machine and a box must not disagree either.

    The declared default, not ``Settings().db_path``: that one picks up
    TONADO_DB_PATH from the environment and from .env, so a developer with a
    throwaway database (tools/journeys/README.md) would be told off by a guard
    that is about the code, not about their shell.
    """
    assert Settings.model_fields["db_path"].default == Path(DB_PATH)


def test_no_second_root_for_the_configuration() -> None:
    """``data_dir`` was a third root nothing ever read. It must stay gone."""
    assert "data_dir" not in Settings.model_fields
    installer = INSTALL_SH.read_text(encoding="utf-8")
    # The one allowed mention of the old place is the migration that moves a
    # database away from it; every other one would be a second root again.
    leftovers = [
        line
        for line in installer.splitlines()
        if "/tonado/config" in line.replace(CONFIG_DIR, "")
        and "OLD_CONFIG_DIR" not in line
    ]
    assert not leftovers, f"install.sh names a second configuration directory: {leftovers}"


def test_an_older_script_install_keeps_its_database() -> None:
    """Re-running the installer must not silently start from an empty one."""
    installer = INSTALL_SH.read_text(encoding="utf-8")
    assert 'OLD_CONFIG_DIR="/home/${TONADO_USER}/tonado/config"' in installer
    assert 'mv "$OLD_DB" "$CONFIG_DIR/tonado.db"' in installer
    # Only when the new place is still empty — never overwrite a live database.
    assert '[ ! -e "$CONFIG_DIR/tonado.db" ]' in installer


def test_the_configuration_directory_belongs_to_the_service_user_at_once() -> None:
    """It is created as root, and the service restarts long before the
    recursive chown at the end of the script. Without an immediate chown the
    app cannot create its database and crash-loops while the installer still
    reports success."""
    installer = INSTALL_SH.read_text(encoding="utf-8")
    create_at = installer.find(
        '\ninstall -d -o "$TONADO_USER" -g "$TONADO_USER" -m 700 "$CONFIG_DIR"\n'
    )
    restart_at = installer.find("systemctl restart tonado.service")
    assert create_at != -1, (
        "the configuration directory is not created with owner and mode in one step"
    )
    assert create_at < restart_at, (
        "the directory is still root-owned when the service is restarted"
    )


def test_nothing_follows_a_link_where_the_service_user_can_place_one() -> None:
    """Both directories belong to the service user, so every path is input.

    A link in place of the configuration directory would make root hand that
    user one of its own files — /usr/local/lib/tonado, say, whose whole point
    is that the service user cannot rewrite the helpers root executes.
    """
    installer = INSTALL_SH.read_text(encoding="utf-8")
    assert 'if [ -L "$CONFIG_DIR" ]; then' in installer, (
        "a linked configuration directory is followed instead of refused"
    )
    # The migration checks both ends, and never chowns through a link.
    assert '[ ! -L "$OLD_DB" ]' in installer
    assert '[ ! -L "$CONFIG_DIR/tonado.db" ]' in installer
    assert '[ ! -e "$CONFIG_DIR/tonado.db" ]' in installer, (
        "-f alone accepts a directory or a link at the destination"
    )
    assert "chown -h" in installer, "chown without -h follows a link to its target"
    assert 'chown "$TONADO_USER:$TONADO_USER" "$CONFIG_DIR"/tonado.db*' not in installer, (
        "a glob chowns whatever the service user put there in the meantime"
    )


def test_the_image_creates_that_directory_for_the_app_alone() -> None:
    """The app can only write there if the directory exists and is its own.

    700, not 755: the database holds the parent PIN, the WiFi password and the
    token secret of this box, and the mpd user is in the pi group.
    """
    finalize = FINALIZE.read_text(encoding="utf-8")
    assert f"install -d -o pi -g pi -m 700 {CONFIG_DIR}" in finalize


def test_the_installer_creates_it_after_the_checkout() -> None:
    """git clone refuses a destination that is not empty.

    Creating the configuration directory before the clone breaks a fresh
    script installation outright, and the installer is the one path nobody
    exercises regularly — so the order is asserted rather than remembered.
    """
    installer = INSTALL_SH.read_text(encoding="utf-8")
    mkdir_at = installer.find('install -d -o "$TONADO_USER"')
    clone_at = installer.find("git clone https://github.com/t13gazh/tonado.git")
    assert mkdir_at != -1, "install.sh never creates the configuration directory"
    assert clone_at != -1, "install.sh no longer clones the repository"
    assert clone_at < mkdir_at, (
        "the configuration directory is created before the clone — "
        "git clone will refuse the non-empty destination"
    )
