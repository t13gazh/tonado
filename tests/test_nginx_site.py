"""The nginx site: one source, and a missing build asset stays missing.

Two things are guarded here.

The ``/_app/`` rule. Without it the SPA fallback answers a request for a
build asset with index.html and status 200, so a browser parses a web page as
a script. It happens during an update, while a phone still asks for the files
the previous version had. The service worker stopped storing such answers in
0.4.9 — this is the cause itself.

And the fact that there is now exactly one site file. It used to be a
here-document in ``system/install.sh`` and a second one in the pi-gen substage,
and they drifted: the image answered the connectivity probes of Android,
Windows and Apple, the installer did not, so a box set up by script never
opened its captive portal by itself.

What cannot be checked here: ``nginx -t``. No nginx on a workstation, so the
structural check below stands in for it and the real one belongs to the box.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SITE = REPO / "system" / "nginx" / "tonado.conf"
INSTALL_SH = REPO / "system" / "install.sh"
UPDATE_SH = REPO / "system" / "update-system.sh"
STAGE = (
    REPO
    / "scripts"
    / "pi-gen-stage"
    / "stage-tonado"
    / "03-tonado-config"
    / "00-run.sh"
)

BASH = shutil.which("bash")
needs_bash = pytest.mark.skipif(BASH is None, reason="bash not available")


def test_a_missing_build_asset_is_a_404_not_the_start_page() -> None:
    text = SITE.read_text(encoding="utf-8")
    block = re.search(
        r"location /_app/ \{(.*?)\}", text, re.DOTALL
    )
    assert block, "the site has no /_app/ location"
    assert "try_files $uri =404;" in block.group(1), (
        "/_app/ still falls through to the start page"
    )

    # The order matters: nginx picks the longest matching prefix, so /_app/
    # wins over / regardless of position — but a second, later /_app/ block
    # would be a duplicate nginx refuses to load.
    assert text.count("location /_app/") == 1


def test_the_site_exists_once_and_every_path_installs_that_file() -> None:
    assert SITE.exists()
    for script in (INSTALL_SH, STAGE, UPDATE_SH):
        text = script.read_text(encoding="utf-8")
        assert "nginx/tonado.conf" in text, (
            f"{script.name} does not use the shared site file"
        )
        assert "cat > /etc/nginx/sites-available/tonado" not in text, (
            f"{script.name} writes its own copy of the site again"
        )


def test_the_connectivity_probes_are_answered_everywhere() -> None:
    """The drift that made this one file: only the image had these."""
    text = SITE.read_text(encoding="utf-8")
    for probe in (
        "/generate_204",
        "/gen_204",
        "/connecttest.txt",
        "/ncsi.txt",
        "/hotspot-detect.html",
        "/library/test/success.html",
    ):
        assert f"location = {probe}" in text, f"no answer for {probe}"


def test_the_site_is_structurally_sound() -> None:
    """Stands in for `nginx -t`, which needs an nginx.

    One source file for every box means a typo here takes the web interface
    off all of them at once, so braces, semicolons and the one server block
    are checked rather than assumed.
    """
    text = SITE.read_text(encoding="utf-8")
    code = "\n".join(
        line.split("#", 1)[0] if not line.strip().startswith("#") else ""
        for line in text.splitlines()
    )
    assert code.count("{") == code.count("}"), "unbalanced braces"
    assert len(re.findall(r"^\s*server\s*\{", code, re.MULTILINE)) == 1

    depth = 0
    for lineno, line in enumerate(code.splitlines(), start=1):
        depth += line.count("{") - line.count("}")
        assert depth >= 0, f"a brace closes too early on line {lineno}"
        stripped = line.strip()
        if not stripped or stripped.endswith(("{", "}", ";")):
            continue
        # A directive continued on the next line is the only thing left.
        assert stripped.endswith(","), f"line {lineno} ends without a semicolon: {stripped}"
    assert depth == 0


def test_root_never_reads_the_site_out_of_the_checkout() -> None:
    """The integrity boundary of section 7.5 also covers nginx configuration.

    The update path must take the file from its own clone of the remote, not
    from /opt/tonado, which the service user can write.
    """
    text = UPDATE_SH.read_text(encoding="utf-8")
    assert '"$SRC/nginx/tonado.conf"' in text
    assert "/opt/tonado/system" not in text


# --------------------------------------------------------------------------
# The update path's own behaviour, run for real
# --------------------------------------------------------------------------


def _nginx_block() -> str:
    """The site-refresh section of update-system.sh, verbatim."""
    text = UPDATE_SH.read_text(encoding="utf-8")
    start = text.index("NGINX_SITE=/etc/nginx/sites-available/tonado")
    end = text.index("\nsystemctl daemon-reload", start)
    return text[start:end]


def _fake_box(tmp_path: Path, *, site_content: str, nginx_ok: bool = True):
    """A stand-in for the three paths the section touches, plus nginx shims.

    All three, not only the site file: the section skips itself when nginx is
    absent, and on a workstation /etc/nginx is always absent. Redirecting only
    the file would make every test below measure that skip and pass without
    running anything — which is exactly what happened once.
    """
    src = tmp_path / "src" / "nginx"
    src.mkdir(parents=True, exist_ok=True)
    (src / "tonado.conf").write_text("server { listen 80; }\n", encoding="utf-8")

    available = tmp_path / "available"
    available.mkdir(exist_ok=True)
    enabled = tmp_path / "enabled"
    enabled.mkdir(exist_ok=True)
    site = available / "tonado"
    link = enabled / "tonado"
    if site_content:
        site.write_text(site_content, encoding="utf-8")
        link.write_text(site_content, encoding="utf-8")  # stands in for the link

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    calls = tmp_path / "calls.log"
    (bin_dir / "nginx").write_text(
        f"#!/bin/bash\nexit {0 if nginx_ok else 1}\n", encoding="utf-8"
    )
    (bin_dir / "systemctl").write_text(
        f'#!/bin/bash\necho "systemctl $*" >> "{calls}"\n', encoding="utf-8"
    )
    for f in bin_dir.iterdir():
        f.chmod(0o755)

    body = (
        _nginx_block()
        .replace(
            "NGINX_SITE=/etc/nginx/sites-available/tonado", f'NGINX_SITE="{site}"'
        )
        .replace(
            "NGINX_LINK=/etc/nginx/sites-enabled/tonado", f'NGINX_LINK="{link}"'
        )
        .replace("[ ! -d /etc/nginx/sites-available ]", f'[ ! -d "{available}" ]')
        .replace("-o root -g root ", "")  # no root here
    )
    assert "/etc/nginx" not in body, "an absolute nginx path was left in the block"

    script = tmp_path / "block.sh"
    script.write_text(
        f'#!/bin/bash\nset -euo pipefail\nSRC="{tmp_path}/src"\n'
        f'WORK_DIR="{tmp_path}"\nREF=release\n' + body,
        encoding="utf-8",
    )

    def run():
        return subprocess.run(
            [BASH, str(script)],
            capture_output=True,
            text=True,
            env={**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"},
        )

    return {"run": run, "site": site, "link": link, "calls": calls}


@needs_bash
@pytest.mark.parametrize("nginx_ok", [True, False], ids=["accepted", "refused"])
def test_a_site_that_fails_nginx_t_is_put_back(tmp_path: Path, nginx_ok: bool) -> None:
    """A box answering with the previous site beats one with no web server."""
    previous = "server { listen 80; # previous\n}\n"
    box = _fake_box(tmp_path, site_content=previous, nginx_ok=nginx_ok)

    result = box["run"]()

    assert result.returncode == 0, result.stderr
    if nginx_ok:
        assert box["site"].read_text(encoding="utf-8") == "server { listen 80; }\n"
        assert "reload nginx" in box["calls"].read_text(encoding="utf-8")
    else:
        assert box["site"].read_text(encoding="utf-8") == previous, (
            "a site that nginx refuses was left in place"
        )
        calls = box["calls"]
        assert not calls.exists() or "reload" not in calls.read_text(encoding="utf-8")


@needs_bash
def test_an_unchanged_site_is_not_reloaded(tmp_path: Path) -> None:
    """Reloading on every update would be noise, and the comparison is cheap."""
    box = _fake_box(tmp_path, site_content="server { listen 80; }\n")

    result = box["run"]()

    assert result.returncode == 0, result.stderr
    assert "unchanged" in result.stdout
    assert not box["calls"].exists(), "an unchanged site still triggered a reload"


@needs_bash
def test_a_site_nobody_enabled_is_enabled(tmp_path: Path) -> None:
    """Without the link nginx never reads the file.

    `nginx -t` would then test a configuration the candidate is not part of,
    pass, and the rule would never reach the box while the script says OK.
    """
    box = _fake_box(tmp_path, site_content="server { listen 80; }\n")
    box["link"].unlink()

    result = box["run"]()

    assert result.returncode == 0, result.stderr
    assert box["link"].exists(), "the site was left disabled"
    assert "unchanged" not in result.stdout, (
        "an unlinked site counted as up to date"
    )


@needs_bash
def test_a_box_without_nginx_is_not_left_half_updated(tmp_path: Path) -> None:
    """`set -e` would end the run before daemon-reload, with the helpers and
    units already replaced."""
    box = _fake_box(tmp_path, site_content="")
    import shutil as _shutil

    _shutil.rmtree(tmp_path / "available")

    result = box["run"]()

    assert result.returncode == 0, result.stderr
    assert "skipped" in result.stdout
