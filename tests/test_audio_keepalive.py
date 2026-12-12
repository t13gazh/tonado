"""system/audio-keepalive.sh: only I2S boxes get the mixer, foreign files survive."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "system" / "audio-keepalive.sh"
BASH = shutil.which("bash")

pytestmark = pytest.mark.skipif(BASH is None, reason="bash not available on PATH")

AMP = "dtoverlay=hifiberry-dac\n"
NO_AMP = "dtparam=audio=on\n#dtoverlay=hifiberry-dac\n"


def _run(tmp: Path, mode: str, config: str) -> subprocess.CompletedProcess[str]:
    """Run a copy of the script pointed at fixture files."""
    boot = tmp / "config.txt"
    boot.write_text(config, encoding="utf-8", newline="\n")
    src = SCRIPT.read_text(encoding="utf-8")
    for old, new in (
        (
            'BOOT_CONFIG="/boot/firmware/config.txt"\n'
            '[ ! -f "$BOOT_CONFIG" ] && BOOT_CONFIG="/boot/config.txt"',
            f'BOOT_CONFIG="{boot.as_posix()}"',
        ),
        ('ASOUND_CONF="/etc/asound.conf"', f'ASOUND_CONF="{(tmp / "asound.conf").as_posix()}"'),
    ):
        assert old in src
        src = src.replace(old, new)
    patched = tmp / "audio-keepalive.sh"
    patched.write_text(src, encoding="utf-8", newline="\n")
    return subprocess.run([BASH, str(patched), mode], capture_output=True, text=True, timeout=30)


def test_amp_gets_the_mixer_and_loses_it_again(tmp_path: Path) -> None:
    conf = tmp_path / "asound.conf"
    assert _run(tmp_path, "configure", AMP).returncode == 0
    assert "type dmix" in conf.read_text(encoding="utf-8")
    assert _run(tmp_path, "configure", NO_AMP).returncode == 0
    assert not conf.exists()


@pytest.mark.parametrize("config", [AMP, NO_AMP])
def test_foreign_asound_conf_is_never_touched(tmp_path: Path, config: str) -> None:
    conf = tmp_path / "asound.conf"
    conf.write_text("pcm.!default { type hw card 0 }\n", encoding="utf-8")
    assert _run(tmp_path, "configure", config).returncode == 0
    assert conf.read_text(encoding="utf-8") == "pcm.!default { type hw card 0 }\n"
    # ...and then nothing may hold the card: the other sounds could not play.
    assert _run(tmp_path, "play", AMP).returncode == 0


def test_play_does_nothing_without_an_amp(tmp_path: Path) -> None:
    assert _run(tmp_path, "play", NO_AMP).returncode == 0
